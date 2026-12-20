"""Rosé Pine controls, album artwork, synced lyrics and music picker."""

import bisect
import curses
from functools import lru_cache
import os
import time
from pathlib import Path
import unicodedata
from urllib.parse import unquote, urlsplit

from wcwidth import wcwidth, wcswidth

from sonora_ipc import NOT_RUNNING, performance_profile
from sonora_nap import TAPE, Tabby

try:
    from pinfetch import image
except ImportError:
    image = None  # Standalone Sonora can run without the Pinfetch artwork helper.


def clean(text):
    return "".join(c if unicodedata.category(c) not in ("Cc", "Cs") else " "
                   for c in str(text or ""))


def clip(text, width):
    if isinstance(text, str) and len(text) <= 512:
        return _short_clip(text, width)
    return _clip(text, width)


def _clip(text, width):
    if width < 1:
        return ""
    text = clean(text)
    if wcswidth(text) <= width:
        return text
    used = 0
    for index, char in enumerate(text):
        used += max(0, wcwidth(char))
        if used >= width:
            return text[:index].rstrip() + "…"
    return text


_short_clip = lru_cache(maxsize=128)(_clip)


def wrap(text, width, limit):
    """Balance short phrases across two lines, measuring terminal cells."""
    text = clean(text).strip()
    lines = []
    while len(lines) + 1 < limit and width > 2:
        total = wcswidth(text)
        if total <= width:
            break
        split = 0
        used = 0
        balanced = []
        for i, char in enumerate(text):
            if char == " ":
                split = i
                remaining = total - used - 1
                if remaining <= width:
                    balanced.append((abs(used - remaining), i))
            used += max(0, wcwidth(char))
            if used > width:
                split = split or i
                break
        if balanced:
            split = min(balanced)[1]
        if not split:
            break
        lines.append(text[:split].rstrip())
        text = text[split:].lstrip()
    return [*lines, clip(text, width)]


def timestamp(microseconds):
    minutes, seconds = divmod(microseconds // 1_000_000, 60)
    return f"{minutes}:{seconds:02d}"


class Cover:
    """Reuse Pinfetch's tmux image transport, deleting only our own placement."""

    def __init__(self):
        self.key = None
        self.visible = False
        self.image_id = (int.from_bytes(os.urandom(4), "big") or 1) if os.getenv("TMUX") else None

    def update(self, request):
        if image is None or request == self.key:
            return
        if self.visible and self.image_id:
            image.clear(self.image_id)
        self.visible = False
        self.key = request
        if request:
            url, x, y, cols, rows = request
            parsed = urlsplit(url)
            if parsed.scheme == "file" and parsed.netloc in ("", "localhost"):
                path = Path(unquote(parsed.path))
                if path.is_file():
                    self.visible = image.place(path, cols, rows, x, y, self.image_id)


class View:
    def __init__(self, screen):
        self.screen = screen
        # Mark blanks with a nonvisual attribute. ncurses then writes spaces
        # instead of EL, preserving tmux's reusable extended Unicode cells.
        if os.environ.get("TMUX") and hasattr(screen, "bkgdset"):
            screen.bkgdset(" ", curses.A_PROTECT)
        self.cover = Cover()
        self.tabby = Tabby()
        self.layout_key = None
        _, self.active_rate, self.rest_rate = performance_profile()
        self.mascot_tick = None
        self.progress_region = self.lyric_region = self.wave_region = None
        self.progress_key = self.lyric_key = self.wave_key = None
        self.mode_row = self.mode_key = None
        self.rose = curses.A_BOLD
        self.muted = curses.A_DIM
        self.accent = curses.A_BOLD
        self.violet = 0
        if curses.has_colors():
            curses.use_default_colors()
            palette = (curses.COLOR_RED, 8, curses.COLOR_BLUE, curses.COLOR_MAGENTA)
            for pair, color in enumerate(palette, 1):
                curses.init_pair(pair, color if color < curses.COLORS else -1, -1)
            self.rose = curses.color_pair(1)
            self.muted = curses.color_pair(2)
            self.accent = curses.color_pair(3)
            self.violet = curses.color_pair(4)
        self.title = self.rose | curses.A_BOLD
        self.selected = self.rose | curses.A_REVERSE | curses.A_BOLD

    def put(self, row, x, text, style=0, width=None, key=None):
        if row < 0 or row >= self.height or x < 0:
            return
        room = self.right - x
        text = clip(text, room if width is None else min(room, width))
        if text:
            self.screen.addstr(row, x, text, style)
            if key is not None:
                self.hits.append((row, x, x + wcswidth(text), key))

    def center(self, row, text, style=0, key=None, *, left=None):
        left = self.left if left is None else left
        width = self.right - left
        text = clip(text, width)
        self.put(row, left + (width - wcswidth(text)) // 2, text, style, key=key)

    def shortcuts(self, row, items):
        # The whole key-and-label pair is clickable, including the gap.
        gap = 1 if self.width < 30 else 2
        length = sum(len(key) + wcswidth(label) + 1 for key, label, _ in items)
        x = self.left + max(0, (self.width - length - gap * (len(items) - 1)) // 2)
        for key, label, action in items:
            self.put(row, x, key, self.title)
            end = x + len(key) + 1 + wcswidth(label)
            self.put(row, x + len(key) + 1, label)
            if key in ("← →", "↑↓"):
                first = "b" if key == "← →" else "up"
                self.hits.append((row, x, x + 1, first))
                self.hits.append((row, x + len(key) - 1, x + len(key), action))
            else:
                self.hits.append((row, x, end, action))
            x = end + gap

    def clear_rows(self, top, end, left=None):
        left = self.left if left is None else left
        blank = " " * (self.right - left)
        for row in range(top, end):
            self.screen.addstr(row, left, blank)

    def mascot_rows(self):
        if self.width >= 40 and self.height >= 26:
            return 7
        if self.width >= 30 and self.height >= 20:
            return 5
        return 0

    def mascot_active(self, app):
        return (not self.small and not app.mode and self.tabby.animate
                and curses.has_colors() and curses.COLORS >= 8
                and (not app.online or self.mascot_rows()))

    def next_redraw(self, app, now):
        deadline = float("inf")
        if self.mascot_active(app):
            rate = self.active_rate if app.status == "Playing" else self.rest_rate
            deadline = (int(now * rate) + 1) / rate
        if app.status == "Playing" and self.progress_region:
            # The visible timestamp and the filled progress cells change at
            # different boundaries, even on a track with no known duration.
            pos = app.position
            next_pos = (pos // 1_000_000 + 1) * 1_000_000
            _, left = self.progress_region
            length = app.meta.get("mpris:length", 0)
            size = self.right - left - len(timestamp(pos)) - len(timestamp(length)) - 2
            if length > 0 and size > 0:
                cell = pos * size // length + 1
                if cell < size:
                    next_pos = min(next_pos, (cell * length + size - 1) // size)
            deadline = min(deadline, now + (next_pos - pos) / 1_000_000)
        if app.status == "Playing" and self.lyric_region and app.starts:
            index = bisect.bisect_right(app.starts, app.position // 1000)
            if index < len(app.starts):
                deadline = min(deadline, now + (app.starts[index] * 1000 - app.position) / 1_000_000)
        return deadline

    def draw(self, app, now=None):
        if now is None:
            now = time.monotonic()
        self.height, cols = self.screen.getmaxyx()
        self.left = 2 if cols >= 36 else 1
        self.right = cols - self.left
        self.width = self.right - self.left
        self.small = self.height < 11 or self.width < 16
        notice = "Mengirim pilihan ke Sonora…" if "play" in app.jobs else app.notice
        modes = getattr(app, "shuffle", None) is not None and app.loop is not None
        layout = (self.height, cols, app.online, app.status, app.status_note, app.wave_view,
                  app.meta, notice, modes, getattr(app, "source", None))
        rate = self.active_rate if app.status == "Playing" else self.rest_rate
        tick = int(now * rate)
        if not app.mode and layout == self.layout_key:
            dirty = False
            mascot_dirty = tick != self.mascot_tick and self.mascot_active(app)
            self.mascot_tick = tick
            if mascot_dirty:
                if app.online:
                    self.clear_rows(0, self.mascot_rows())
                    self.heading(app, interactive=False)
                else:
                    self.offline(self.offline_top, app.status_note, incremental=True)
                dirty = True
            if self.progress_region:
                dirty = self.render_progress(app) or dirty
            if self.lyric_region:
                dirty = self.render_lyrics(app) or dirty
            if self.wave_region:
                dirty = self.render_spectrum(app) or dirty
            if self.mode_row is not None:
                dirty = self.render_modes(app) or dirty
            if dirty:
                self.screen.refresh()
            return
        self.layout_key = None if app.mode else layout
        self.mascot_tick = tick
        self.progress_region = self.lyric_region = self.wave_region = None
        self.progress_key = self.lyric_key = self.wave_key = None
        self.mode_row = self.mode_key = None
        self.hits = []
        self.art = None
        self.screen.erase()
        if self.small:
            self.center(0, "Sonora", self.title)
            self.center(2, "Perbesar panel", self.muted)
        elif app.mode:
            self.browser(app)
        else:
            self.player(app, modes)
        if notice:
            self.put(self.height - 1, self.left, " " * self.width)
            self.center(self.height - 1, notice, self.title)
        # Kitten writes placeholders directly to the terminal, outside curses.
        if self.art != self.cover.key:
            self.screen.clearok(True)
        self.screen.refresh()
        self.cover.update(self.art)

    def heading(self, app, interactive=True):
        mascot_rows = self.mascot_rows() if app.online else 0
        top = mascot_rows - 3 if mascot_rows else int(self.height >= 23)
        divider = mascot_rows - 1 if mascot_rows else top + 1
        compact = mascot_rows == 5 and self.width < 36
        self.put(top, self.left, "Sonora" if compact else "  Sonora", self.title, key="o" if interactive else None)
        status = {"Playing": "Memutar", "Paused": "Dijeda", "Stopped": "Berhenti",
                  "Buffering": "Memuat"}
        label = status.get(app.status, "Siap" if app.online else "Offline")
        if self.width >= 22:
            if not compact:
                label = "● " + label
            self.put(top, self.right - len(label), label, self.accent)
        self.put(divider, self.left, "─" * self.width, self.muted)
        artists = app.meta.get("xesam:artist") or ()
        rainy = any(name.strip().casefold() == "radiohead" for name in artists)
        if mascot_rows:
            width = min(self.width, 41)
            self.tabby.draw(self.screen, 0, self.left + (self.width - width) // 2,
                            width, mascot_rows, app.status, rainy=rainy, tick=self.mascot_tick)
        elif app.online:
            face = " (=^o^=) ♪ " if app.status == "Playing" else " (=-.-=) "
            self.center(divider, " (=T.T=) " if rainy else face, self.violet if rainy else self.rose)
        return divider + 1

    def player(self, app, modes):
        roomy = self.height >= 23
        top = self.heading(app)
        if not app.online:
            self.offline_top = top
            self.offline(top, app.status_note)
            return
        modes = modes and bool(app.meta.get("xesam:title"))
        footer = self.height - (4 if roomy or modes else 3)
        if modes:
            self.mode_row = footer
        if not app.meta.get("xesam:title"):
            mid = (top + footer) // 2
            self.center(mid - 1, app.status_note or "Belum ada lagu", curses.A_BOLD)
            if getattr(app, "source", None) == "spotify" and app.status_note.startswith("Spasi untuk"):
                self.center(mid + 1, " p  Pilih playlist " if self.width >= 18 else " p Playlist ",
                            self.selected, "p")
                if self.width >= 34 and mid + 3 < footer:
                    self.center(mid + 3, "Di daftar, tekan 0 Urut atau S Acak", self.accent)
            else:
                self.center(mid + 1, "  o  Buka Sonora ↗  ", self.selected, "o")
        else:
            self.track(app, top + int(roomy), footer)

        if modes:
            self.render_modes(app)
        elif roomy:
            self.put(footer, self.left, "─" * self.width, self.muted)
        if self.width >= 38:
            self.shortcuts(self.height - 3, [("/", "Cari lagu", "/"), ("p", "Playlist", "p"),
                                             ("o", "Buka Sonora", "o")])
            action = "Jeda" if app.status == "Playing" else "Putar"
            self.shortcuts(self.height - 2, [("← →", "Lagu", "n"), ("Spasi", action, " "),
                                             ("q", "Tutup", "q")])
        else:
            self.shortcuts(self.height - 3, [("/", "Cari", "/"), ("p", "Playlist", "p")])
            self.shortcuts(self.height - 2, [("o", "Buka", "o"), ("q", "Tutup", "q")])

    def render_modes(self, app):
        """Stable hit areas as state changes, even while paused or showing lyrics."""
        key = app.shuffle, app.loop
        if self.mode_key == key:
            return False
        row = self.mode_row
        fresh = self.mode_key is None
        if not fresh:
            self.clear_rows(row, row + 1)
        self.mode_key = key
        shuffle, loop = key
        if self.width >= 28:
            single, all_tracks = ("Ulang satu", "Ulang semua") if self.width >= 40 else ("Satu", "Semua")
            buttons = [("0", "Urut", not shuffle and loop == "None"), ("S", "Acak", shuffle),
                       ("1", single, loop == "Track"), ("R", all_tracks, loop == "Playlist")]
        else:
            repeat = {"Playlist": "Semua", "Track": "Satu "}.get(loop, "Mati ")
            buttons = [("S", "Acak" if shuffle else "Urut", shuffle), ("R", repeat, loop != "None")]
        size = sum(len(label) + 2 for _, label, _ in buttons)
        gap = min(3, (self.width - size) // (len(buttons) - 1))
        x = self.left + (self.width - size - gap * (len(buttons) - 1)) // 2
        for shortcut, label, active in buttons:
            end = x + 2 + len(label)
            if active:
                self.put(row, x, shortcut + " " + label, self.selected)
            else:
                self.put(row, x, shortcut, self.title)
                self.put(row, x + 2, label, self.accent)
            if fresh:
                self.hits.append((row, x, end, shortcut))
            x = end + gap
        return True

    def offline(self, top, note, incremental=False):
        button = self.height - (5 if self.height >= 20 else 4)
        show_note = note and (note != NOT_RUNNING or self.width < 22)
        end = button - (2 if show_note else 0)
        rows = min(18, end - top - int(self.height >= 16))
        width = min(41, self.width)
        self.tabby.draw(self.screen, top + (end - top - rows) // 2,
                        self.left + (self.width - width) // 2, width, rows, incremental=incremental, tick=self.mascot_tick)
        if incremental:
            return
        if show_note:
            self.center(button - 2, note, curses.A_BOLD)
        label = "  o  Buka Sonora ↗  " if self.width >= 20 else " o Buka Sonora "
        self.center(button, label, self.selected, "o")
        self.shortcuts(self.height - 2, [("q", "Tutup", "q")])

    def track(self, app, top, end):
        roomy = self.height >= 23
        size = min(11, max(5, self.height - 20), (self.width - 19) // 2)
        art = app.meta.get("mpris:artUrl", "")
        show_art = bool(image and art and size >= 5 and self.height >= 18)
        start = self.left
        rows = 5 if self.height >= 14 else 3
        if show_art:
            rows = size
            # Center the smaller cover in its slot so playback controls stay put.
            cover = max(5, round(size * 0.7))
            inset = size - cover
            self.art = (art, self.left + inset, top + inset // 2, cover * 2, cover)
            start += 2 * size + 2
        room = self.right - start
        title = wrap(app.meta["xesam:title"], room, 2 if rows >= 5 else 1)
        side_progress = show_art and rows >= 7 and room >= 19
        controls = top + rows - (3 if side_progress else 1)
        y = top + max(0, (controls - top - len(title) - 2) // 2)
        for line in title:
            self.center(y, line, curses.A_BOLD, left=start)
            y += 1
        self.center(y, " · ".join(app.meta.get("xesam:artist", [])), self.rose, left=start)
        if rows >= 5:
            self.center(y + 1, app.meta.get("xesam:album", ""), self.muted, left=start)
        pause = "" if app.status == "Playing" else ""
        middle = start + (room - 1) // 2
        spread = min(10, room // 3)
        self.put(controls, middle - spread - 1, "  ", self.accent, key="b")
        self.put(controls, middle - 2, f"  {pause}  ", self.selected, key=" ")
        self.put(controls, middle + spread - 1, "  ", self.accent, key="n")
        progress = top + rows - 1 if side_progress else top + rows + int(roomy)
        if progress < self.height - 3:
            self.progress_region = (progress, start if side_progress else self.left)
            self.render_progress(app)
        tabs = progress + 1 + int(roomy)
        if end - tabs < 2:
            return
        if self.width >= 26:
            lyrics, wave = " l  Lirik ", " v  Spektrum "
        else:
            lyrics, wave = " l Lirik", " v Bar"
        x = self.left + max(0, (self.width - len(lyrics) - len(wave) - 2) // 2)
        self.put(tabs, x, lyrics, self.muted if app.wave_view else self.selected, key="l")
        self.put(tabs, x + len(lyrics) + 2, wave, self.selected if app.wave_view else self.muted, key="v")
        start = tabs + 1
        if app.wave_view:
            self.wave_region = (start, end)
            self.render_spectrum(app)
        else:
            self.lyric_region = (start, end)
            self.render_lyrics(app)

    def render_progress(self, app):
        y, start = self.progress_region
        length = app.meta.get("mpris:length", 0)
        left = timestamp(app.position)
        right = timestamp(length) if length else "--:--"
        size = self.right - start - len(left) - len(right) - 2
        at = min(size - 1, app.position * size // length) if size > 0 and length > 0 else 0
        key = left, right, at
        if key == self.progress_key:
            return False
        if self.progress_key:
            self.clear_rows(y, y + 1, start)
        self.progress_key = key
        self.put(y, start, left, self.rose)
        self.put(y, self.right - len(right), right, self.muted)
        if size > 0:
            x = start + len(left) + 1
            self.put(y, x, "━" * at + "●", self.rose)
            self.put(y, x + at + 1, "─" * (size - at - 1), self.muted)
        return True

    def render_lyrics(self, app):
        index = (bisect.bisect_right(app.starts, app.position // 1000) - 1
                 if app.starts else app.line_index)
        start, end = self.lyric_region
        key = app.lines, index, app.lyric_note if not app.lines else ""
        if key == self.lyric_key:
            return False
        if self.lyric_key:
            self.clear_rows(start, end)
        self.lyric_key = key
        self.lyrics(app, start, end, index)
        return True

    def lyrics(self, app, start, end, index):
        mid = (start + end - 1) // 2
        if not app.lines:
            self.center(mid, app.lyric_note, self.muted)
            return
        current = app.lines[index] if index >= 0 else ""
        width = self.width - 2 if self.width >= 30 else self.width
        main = wrap(current or "♪", width, min(3, end - start))
        top = start + (end - start - len(main)) // 2
        for i, line in enumerate(main):
            self.center(top + i, line, self.title)
        # Show one phrase on each side, keeping space around the active line.
        gap = int(end - start >= len(main) + 6)
        before = top - gap
        after = top + len(main) + gap
        if index > 0 and before > start:
            previous = wrap(app.lines[index - 1], width, min(2, before - start))
            for y, line in enumerate(previous, before - len(previous)):
                self.center(y, line, self.muted)
        if index + 1 < len(app.lines) and after < end:
            following = wrap(app.lines[index + 1], width, min(2, end - after))
            for y, line in enumerate(following, after):
                self.center(y, line, self.muted)

    def render_spectrum(self, app):
        start, end = self.wave_region
        mid = (start + end) // 2
        if app.status != "Playing":
            if self.wave_key is not None:
                return False
            self.wave_key = ()
            if (app.status == "Paused" and self.width >= len(TAPE[0]) and end - start >= 6
                    and curses.has_colors() and curses.COLORS >= 8):
                self.tabby.draw_pixels(self.screen, mid - 2,
                                       self.left + (self.width - len(TAPE[0])) // 2, TAPE)
            else:
                self.center(mid, "Dijeda" if app.status == "Paused" else "Berhenti", self.muted)
            return True
        bar_width = 2 if self.width >= 32 else 1
        count = min(26, (self.width + 1) // (bar_width + 1))
        levels = app.sample(count)
        height = min(10, end - start - int(end - start >= 5))
        heights = tuple(max(1, round(level * height * 8)) for level in levels)
        previous = self.wave_key
        if heights == previous:
            return False
        self.wave_key = heights
        if previous is not None and len(previous) != len(heights):
            self.clear_rows(start, end)
            previous = None
        if not heights:
            self.center(mid, "Menunggu audio Sonora…", self.muted)
            return True
        # Leave the spare row next to the mode buttons instead of the tabs.
        bottom = end - 1 - (end - start - height + int(self.mode_row is not None)) // 2
        colors = (self.accent, self.violet, self.rose)
        shades = " ▁▂▃▄▅▆▇█"
        for row in range(height):
            offset = row * 8
            steps = tuple(min(8, max(0, value - offset)) for value in heights)
            if previous and steps == tuple(min(8, max(0, value - offset)) for value in previous):
                continue
            bars = " ".join(shades[value] * bar_width for value in steps)
            self.center(bottom - row, bars, colors[row * len(colors) // height])
        return True

    def page_size(self):
        return max(1, (self.height - 11) // (2 if self.height >= 16 else 1))

    def browser(self, app):
        self.put(0, self.left, "  Sonora", self.title, key="escape")
        if self.width >= 24:
            self.put(0, self.right - 12, "Esc  Kembali", self.muted, key="escape")
        self.put(2, self.left, "  Lagu  ", self.selected if app.mode == "song" else self.muted,
                 key="song")
        self.put(2, self.left + 9, "  Playlist  ",
                 self.selected if app.mode == "playlist" else self.muted, key="playlist")
        prompt = "Judul atau artis" if app.mode == "song" else "Nama playlist"
        query = app.detail.title if app.detail else app.query
        if app.editing:
            while query and wcswidth(query) > self.width - 5:
                query = query[1:]
        field = query or (" " + prompt if app.editing else prompt)
        self.put(4, self.left, ("♫  " if app.detail else "  ") + field, 0 if query else self.muted)
        if app.editing:
            self.put(4, self.left + 3 + wcswidth(query), "▏", self.title)
        self.hits.append((4, self.left, self.right, "edit"))
        self.put(5, self.left, "─" * self.width, self.rose if app.editing else self.muted)
        caption = "Hasil pencarian" if app.searched else (
            "Antrean berikutnya" if app.mode == "song" else "Playlist kamu")
        if app.detail:
            caption = "Isi playlist" if app.detail.link.startswith("spotify:playlist:") else "Isi pilihan"
        self.put(6, self.left, caption, self.muted, self.width - 8)
        if app.items:
            count = f"{app.index + 1}/{len(app.items)}"
            self.put(6, self.right - len(count), count, self.rose)
        else:
            self.center(max(7, self.height // 2), app.list_note, self.muted)

        stride = 2 if self.height >= 16 else 1
        count = self.page_size()
        first = max(0, min(app.index - count // 2, len(app.items) - count))
        for i, item in enumerate(app.items[first:first + count]):
            idx = first + i
            y = 8 + stride * i
            chosen = idx == app.index
            style = self.selected if chosen else 0
            label = (" › " if chosen else "   ") + clip(item.title, self.width - 6)
            self.put(y, self.left, label + " " * max(0, self.width - 3 - wcswidth(label)), style)
            self.put(y, self.right - 3, "  ", style if chosen else self.accent, key=("play", idx))
            self.hits.append((y, self.left, self.right - 3, ("select", idx)))
            if stride == 2 and not (app.mode == "playlist" and item.subtitle == "Playlist"):
                self.put(y + 1, self.left + 3, item.subtitle, self.muted)
                self.hits.append((y + 1, self.left, self.right, ("select", idx)))
        if app.editing:
            keys = [("Enter", "Cari", "enter"), ("↓", "Pilih", "down"), ("Tab", "Ganti", "tab")]
        else:
            keys = [("↑↓", "Pilih", "down"), ("Enter", "Putar", "enter"), ("/", "Cari", "edit")]
        if self.width < 28:
            keys = [("Enter", "Cari" if app.editing else "Putar", "enter"),
                    ("Esc", "Balik", "escape")]
        self.shortcuts(self.height - 2, keys)
        if app.playlist_target() and "play" not in app.jobs:
            labels = ("Urut", "Acak")
            if app.detail and self.width >= 32:
                labels = ("Urut playlist", "Acak playlist")
            elif self.width >= 40:
                labels = ("Putar urut", "Putar acak")
            choices = [("0", labels[0], "0"), ("S", labels[1], "S")]
            if app.source == "spotify" and not app.detail and self.width >= 22:
                choices.append(("i", "Isi playlist" if self.width >= 42 else "Isi", "i"))
            if self.height >= 12 or not app.notice:
                self.shortcuts(self.height - (3 if self.height >= 12 else 1), choices)
