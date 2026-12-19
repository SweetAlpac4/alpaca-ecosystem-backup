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

from sonora_ipc import NOT_RUNNING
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
        self.offline_key = None
        self.wave_key = self.wave_region = self.progress_region = None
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

    def draw(self, app):
        self.height, cols = self.screen.getmaxyx()
        self.left = 2 if cols >= 36 else 1
        self.right = cols - self.left
        self.width = self.right - self.left
        # Spectrum frames arrive faster than the 5 Hz mascot. Between ticks only
        # the progress bar and spectrum can change for a stable, playing track.
        frame = None
        if (app.online and not app.mode and not app.jobs and not app.notice
                and app.wave_view and app.status == "Playing" and getattr(app, "levels", None)):
            frame = (self.height, cols, int(time.monotonic()*5), app.meta.copy(),
                     len(timestamp(app.position)), len(app.levels))
            if frame == self.wave_key and self.wave_region:
                if self.progress_region:
                    self.progress(*self.progress_region, app.position, app.meta.get("mpris:length", 0))
                self.spectrum(app, *self.wave_region)
                self.screen.refresh()
                return
        self.wave_key = frame
        self.wave_region = self.progress_region = None
        key = None
        if not app.online and not app.mode and not app.notice and not app.jobs:
            key = (self.height, cols, app.status_note)
            if key == self.offline_key:
                if self.tabby.animate and not self.small:
                    self.offline(self.offline_top, app.status_note, incremental=True)
                    self.screen.refresh()
                return
        self.offline_key = key
        self.hits = []
        self.art = None
        self.screen.erase()
        self.small = self.height < 11 or self.width < 16
        if self.small:
            self.center(0, "Sonora", self.title)
            self.center(2, "Perbesar panel", self.muted)
        elif app.mode:
            self.browser(app)
        else:
            self.player(app)
        notice = "Mengirim pilihan ke Sonora…" if "play" in app.jobs else app.notice
        if notice:
            self.put(self.height - 1, self.left, " " * self.width)
            self.center(self.height - 1, notice, self.title)
        # Kitten writes placeholders directly to the terminal, outside curses.
        # Force a full repaint only on a change of image or placement.
        if self.art != self.cover.key:
            self.screen.clearok(True)
        self.screen.refresh()
        self.cover.update(self.art)

    def heading(self, app):
        mascot_rows = 0
        if app.online and self.width >= 40 and self.height >= 26:
            mascot_rows = 7
        elif app.online and self.width >= 30 and self.height >= 20:
            mascot_rows = 5
        top = mascot_rows - 3 if mascot_rows else int(self.height >= 23)
        divider = mascot_rows - 1 if mascot_rows else top + 1
        compact = mascot_rows == 5 and self.width < 36
        self.put(top, self.left, "Sonora" if compact else "  Sonora", self.title, key="o")
        status = {"Playing": "Memutar", "Paused": "Dijeda", "Stopped": "Berhenti"}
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
                            width, mascot_rows, app.status, rainy=rainy)
        elif app.online:
            face = " (=^o^=) ♪ " if app.status == "Playing" else " (=-.-=) "
            self.center(divider, " (=T.T=) " if rainy else face, self.violet if rainy else self.rose)
        return divider + 1

    def player(self, app):
        roomy = self.height >= 23
        top = self.heading(app)
        if not app.online:
            self.offline_top = top
            self.offline(top, app.status_note)
            return
        footer = self.height - (4 if roomy else 3)
        if not app.meta.get("xesam:title"):
            mid = (top + footer) // 2
            self.center(mid - 1, app.status_note or "Belum ada lagu", curses.A_BOLD)
            self.center(mid + 1, "  o  Buka Sonora ↗  ", self.selected, "o")
        else:
            self.track(app, top + int(roomy), footer)

        if roomy:
            self.put(footer, self.left, "─" * self.width, self.muted)
        if self.width >= 38:
            self.shortcuts(footer + int(roomy), [("/", "Cari lagu", "/"), ("p", "Playlist", "p"),
                                                 ("o", "Buka Sonora", "o")])
            action = "Jeda" if app.status == "Playing" else "Putar"
            self.shortcuts(self.height - 2, [("← →", "Lagu", "n"), ("Spasi", action, " "),
                                             ("q", "Tutup", "q")])
        else:
            self.shortcuts(footer + int(roomy), [("/", "Cari", "/"), ("p", "Playlist", "p")])
            self.shortcuts(self.height - 2, [("o", "Buka", "o"), ("q", "Tutup", "q")])

    def offline(self, top, note, incremental=False):
        button = self.height - (5 if self.height >= 20 else 4)
        show_note = note and (note != NOT_RUNNING or self.width < 22)
        end = button - (2 if show_note else 0)
        rows = min(18, end - top - int(self.height >= 16))
        width = min(41, self.width)
        self.tabby.draw(self.screen, top + (end - top - rows) // 2,
                        self.left + (self.width - width) // 2, width, rows, incremental=incremental)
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
            self.progress(*self.progress_region, app.position, app.meta.get("mpris:length", 0))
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
            self.spectrum(app, start, end)
        else:
            self.lyrics(app, start, end)

    def progress(self, y, start, position, length):
        left = timestamp(position)
        right = timestamp(length) if length else "--:--"
        size = self.right - start - len(left) - len(right) - 2
        self.put(y, start, left, self.rose)
        self.put(y, self.right - len(right), right, self.muted)
        if size > 0:
            at = min(size - 1, int(position * size / length)) if length > 0 else 0
            x = start + len(left) + 1
            self.put(y, x, "━" * at + "●", self.rose)
            self.put(y, x + at + 1, "─" * (size - at - 1), self.muted)

    def lyrics(self, app, start, end):
        mid = (start + end - 1) // 2
        if not app.lines:
            self.center(mid, app.lyric_note, self.muted)
            return
        if app.starts:
            index = bisect.bisect_right(app.starts, app.position // 1000) - 1
        else:
            index = app.line_index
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

    def spectrum(self, app, start, end):
        mid = (start + end) // 2
        if app.status != "Playing":
            if (app.status == "Paused" and self.width >= len(TAPE[0]) and end - start >= 6
                    and curses.has_colors() and curses.COLORS >= 8):
                self.tabby.draw_pixels(self.screen, mid - 2,
                                       self.left + (self.width - len(TAPE[0])) // 2, TAPE)
            else:
                self.center(mid, "Dijeda" if app.status == "Paused" else "Berhenti", self.muted)
            return
        bar_width = 2 if self.width >= 32 else 1
        count = min(26, (self.width + 1) // (bar_width + 1))
        levels = app.sample(count)
        if not levels:
            self.center(mid, "Menunggu audio Sonora…", self.muted)
            return
        self.wave_region = (start, end)
        height = min(10, end - start - int(end - start >= 5))
        bottom = end - 1 - (end - start - height) // 2
        colors = (self.accent, self.violet, self.rose)
        shades = " ▁▂▃▄▅▆▇█"
        heights = [max(1, round(level * height * 8)) for level in levels]
        for row in range(height):
            bars = " ".join(shades[min(8, max(0, value - row * 8))] * bar_width
                            for value in heights)
            self.center(bottom - row, bars, colors[row * len(colors) // height])

    def browser(self, app):
        self.put(0, self.left, "  Sonora", self.title, key="escape")
        if self.width >= 24:
            self.put(0, self.right - 12, "Esc  Kembali", self.muted, key="escape")
        self.put(2, self.left, "  Lagu  ", self.selected if app.mode == "song" else self.muted,
                 key="song")
        self.put(2, self.left + 9, "  Playlist  ",
                 self.selected if app.mode == "playlist" else self.muted, key="playlist")
        prompt = "Judul atau artis" if app.mode == "song" else "Nama playlist"
        query = app.query
        if app.editing:
            while query and wcswidth(query) > self.width - 5:
                query = query[1:]
        field = query or (" " + prompt if app.editing else prompt)
        self.put(4, self.left, "  " + field, 0 if query else self.muted)
        if app.editing:
            self.put(4, self.left + 3 + wcswidth(query), "▏", self.title)
        self.hits.append((4, self.left, self.right, "edit"))
        self.put(5, self.left, "─" * self.width, self.rose if app.editing else self.muted)
        caption = "Hasil pencarian" if app.searched else (
            "Antrean berikutnya" if app.mode == "song" else "Playlist kamu")
        self.put(6, self.left, caption, self.muted, self.width - 8)
        if app.items:
            count = f"{app.index + 1}/{len(app.items)}"
            self.put(6, self.right - len(count), count, self.rose)
        else:
            self.center(max(7, self.height // 2), app.list_note, self.muted)

        stride = 2 if self.height >= 16 else 1
        count = max(1, (self.height - 11) // stride)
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
            if stride == 2:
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
