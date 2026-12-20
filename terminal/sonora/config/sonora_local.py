"""Optional, audio-only playback of a user-selected local music folder."""
import os
from pathlib import Path
import re

from sonora import Choice
from sonora_ipc import MODE_ACTIONS, config_value, playback_modes

AUDIO = {".wav", ".flac", ".ogg", ".opus", ".mp3", ".m4a", ".aac", ".oga"}
PLAYLIST = {".m3u", ".m3u8"}
LIMIT = 4096
STAMP = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")


def sidecar(track, names):
    for name in names:
        path = track.with_name(name)
        if not path.is_symlink() and path.is_file():
            return path
    return None


def read_text(path):
    with path.open("rb") as source:
        data = source.read(256 * 1024 + 1)
    if len(data) > 256 * 1024:
        raise RuntimeError("Berkas teks melebihi 256 KiB")
    return data.decode("utf-8-sig", "replace").splitlines()


def lyrics(url, cancelled=None):
    from urllib.parse import unquote, urlsplit
    track = Path(unquote(urlsplit(url).path))
    source = sidecar(track, [track.stem + ext for ext in (".lrc", ".txt")])
    return parse_lyrics(read_text(source) if source else ())


def parse_lyrics(lines):
    rows = []
    expanded = 0
    for line in lines:
        stamps = list(STAMP.finditer(line))
        if stamps:
            text = line[stamps[-1].end():].strip()
            expanded += len(text.encode()) * len(stamps)
            if expanded > 256 * 1024 or len(rows) + len(stamps) > LIMIT:
                raise RuntimeError("Lirik terlalu panjang")
            for stamp in stamps:
                ms = (int(stamp[1]) * 60 + int(stamp[2])) * 1000
                ms += int((stamp[3] or "").ljust(3, "0"))
                rows.append(dict(start_ms=ms, text=text))
        elif line.strip() and not line.startswith("["):
            rows.append(dict(text=line.strip()))
        if len(rows) > LIMIT:
            raise RuntimeError("Lirik terlalu panjang")
    if any("start_ms" in row for row in rows):
        rows = sorted((r for r in rows if "start_ms" in r), key=lambda r: r["start_ms"])
    return {"state": "ready", "lines": rows}


class Library:
    """A bounded directory snapshot. Only known regular files can enter the queue."""
    def __init__(self, root, recursive=False, fuzzy=False):
        self.root = Path(root).resolve(strict=True)
        self.recursive = recursive
        self.fuzzy = fuzzy
        tracks, playlists = [], []
        for item in self.files():
            ext = item.suffix.lower()
            if ext in AUDIO | PLAYLIST and not item.is_symlink() and item.is_file():
                (tracks if ext in AUDIO else playlists).append(item)
                if len(tracks) + len(playlists) > LIMIT:
                    raise RuntimeError("Pilih folder dengan maksimal 4096 lagu dan playlist")
        if not tracks:
            raise RuntimeError("Tidak ada lagu lokal di folder ini")
        self.tracks = sorted(tracks)
        self.playlists = sorted(playlists)
        self.loop = "None"
        self.set_queue(self.tracks, None, False)
        self.known = {p.as_uri(): p for p in tracks + playlists}

    def files(self):
        if not self.recursive:
            yield from self.root.iterdir()
            return
        for count, (folder, _, names) in enumerate(os.walk(self.root), 1):
            if count > LIMIT:
                raise RuntimeError("Pilih pustaka dengan maksimal 4096 folder")
            path = Path(folder)
            yield from (path / name for name in names)

    def require_file(self, path):
        if (not path or path.is_symlink() or not path.is_file()
                or not path.resolve().is_relative_to(self.root)):
            raise RuntimeError("Berkas lokal tidak tersedia")

    def set_queue(self, tracks, playlist, shuffled, index=None):
        # Keep the original row for checkpoints, even for duplicate M3U entries.
        order = None
        if shuffled:
            from random import shuffle
            order = list(range(len(tracks)))
            if index is not None:
                order.remove(index)
            shuffle(order)
            if index is not None:
                order.insert(0, index)
        if index is None:
            index = order[0] if order else 0
            if playlist:
                self.require_file(tracks[index])
        self.queue, self.playlist, self.order, self.index = tracks, playlist, order, index

    def set_mode(self, command):
        shuffled, self.loop = playback_modes(command, self.order is not None, self.loop)
        if shuffled != (self.order is not None):
            self.set_queue(self.queue, self.playlist, shuffled, self.index)

    def traversal(self):
        queue, order, index = self.queue, self.order, self.index
        if order is None:
            return queue, range(len(queue)), index
        return queue, order, order.index(index)

    def move(self, step):
        queue, order, cursor = self.traversal()
        target = cursor + step
        if self.loop == "Playlist":
            target %= len(queue)
        elif not 0 <= target < len(queue):
            return False
        self.index = order[target]
        return True

    def upcoming(self):
        queue, order, cursor = self.traversal()
        for row in order[cursor + 1:]:
            yield row, queue[row]
        if self.loop == "Playlist":
            for row in order[:cursor]:
                yield row, queue[row]

    def choices(self, mode, query, cancelled=None):
        if mode == "song" and not query:
            seen = set()
            choices = []
            for row, item in self.upcoming():
                # Plain links select the first match. Disambiguate later copies.
                link = item.as_uri() + (f"#{row}" if item in seen else "")
                seen.add(item)
                choices.append(Choice(item.stem, self.root.name, link))
            return choices
        items = self.playlists if mode == "playlist" else self.tracks
        needle = query.casefold()
        matches = [item for item in items if needle in item.stem.casefold()]
        if not matches and self.fuzzy and 3 <= len(needle) <= 200:
            matches = self.closest(items, needle, cancelled)
        return [Choice(item.stem, self.root.name, item.as_uri()) for item in matches]

    @staticmethod
    def closest(items, needle, cancelled):
        from difflib import SequenceMatcher
        scores = []
        compare = SequenceMatcher(None, needle, autojunk=False)
        for path in items:
            if cancelled and cancelled.is_set():
                return []
            compare.set_seq2(path.stem.casefold())
            if compare.quick_ratio() >= .65 and (score := compare.ratio()) >= .65:
                scores.append((score, path))
        scores.sort(key=lambda hit: (-hit[0], hit[1]))
        return [path for _, path in scores[:30]]

    def select(self, link, mode=None):
        if not isinstance(link, str):
            raise RuntimeError("Berkas lokal tidak tersedia")
        uri, marker, row = link.partition("#")
        item = self.known.get(uri)
        self.require_file(item)
        if mode is not None and (mode not in ("ShuffleOn", "Sequential") or item not in self.playlists):
            raise RuntimeError("Mode putar hanya untuk playlist")
        if marker:
            if (not row.isdecimal() or len(row) > len(str(LIMIT))
                    or int(row) >= len(self.queue) or self.queue[int(row)] != item):
                raise RuntimeError("Antrean sudah berubah")
            self.index = int(row)
            return
        if item in self.playlists:
            tracks = []
            for line in read_text(item):
                if line.strip() and not line.startswith("#"):
                    path = item.parent / line.strip()
                    if self.recursive:
                        path = Path(os.path.normpath(path))
                    if path.suffix.lower() in AUDIO and path.as_uri() in self.known:
                        tracks.append(path)
                    if len(tracks) > LIMIT:
                        raise RuntimeError("Playlist terlalu panjang")
            if not tracks:
                raise RuntimeError("Playlist tidak berisi lagu dari folder ini")
            shuffled = self.order is not None if mode is None else mode == "ShuffleOn"
            self.set_queue(tracks, item.as_uri(), shuffled)
            if mode is not None:
                self.loop = "None"
        elif item in self.queue:
            self.index = next((row for row, track in self.upcoming() if track == item),
                              self.queue.index(item))
        else:
            self.set_queue(self.tracks, None, self.order is not None, self.tracks.index(item))


class Player:
    lyrics = staticmethod(lyrics)

    def __init__(self, root, keep, changed, notice):
        self.library = Library(root, recursive=config_value("library-recursive") == "on",
                               fuzzy=config_value("library-fuzzy") == "on")
        self.choices = self.library.choices
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        self.gst = Gst
        self.pipeline = Gst.ElementFactory.make("playbin")
        sink = Gst.ElementFactory.make("pulsesink")
        if not self.pipeline or not sink:
            raise RuntimeError("Pasang plugin playback dan PulseAudio GStreamer")
        sink.set_property("client-name", "Alpaca Sonora")
        self.pipeline.set_property("audio-sink", sink)
        # GstPlayFlags: disable video, subtitles and visualisation, leave audio intact.
        self.pipeline.set_property("flags", int(self.pipeline.get_property("flags")) & ~(1 | 4 | 8))
        self.bus = self.pipeline.get_bus()
        self.bus.add_signal_watch()
        self.handler = self.bus.connect("message", self.message)
        self.changed, self.notice = changed, notice
        self.keep = keep
        self.serial = 0
        self.status = "Stopped"
        self.session = None
        self.checkpoint_timer = self.resume_position = 0
        saved_position = 0
        if config_value("resume-local") == "on":
            from gi.repository import GLib
            from sonora_session import Session
            self.session = Session(self.library.root)
            saved_position = self.session.restore(self.library)
            self.glib = GLib
        try:
            self.load()
            self.resume_position = saved_position
        except (OSError, RuntimeError):
            self.close()
            raise
        if self.session:
            self.checkpoint_timer = self.glib.timeout_add_seconds(30, self.checkpoint_tick)

    def load(self):
        self.stop()
        path = self.library.queue[self.library.index]
        self.library.require_file(path)
        self.pipeline.set_property("uri", path.as_uri())
        self.serial += 1
        self.meta = {"xesam:title": path.stem, "xesam:url": path.as_uri(),
                     "xesam:album": path.parent.name, "mpris:trackid": "/local/" + str(self.serial)}
        art = sidecar(path, [stem + ext for stem in (path.stem, "cover", "folder")
                             for ext in (".jpg", ".jpeg", ".png")])
        if art:
            self.meta["mpris:artUrl"] = art.as_uri()

    def stop(self):
        self.pipeline.set_state(self.gst.State.NULL)
        self.resume_position = 0
        self.status = "Stopped"

    def checkpoint(self, position=None):
        if not self.session or self.resume_position:
            return
        if position is None:
            if self.status not in ("Playing", "Paused"):
                return
            ok, position = self.pipeline.query_position(self.gst.Format.TIME)
            if not ok or position < 0:
                return
        from sqlite3 import Error as DatabaseError
        try:
            self.session.save(self.library, position)
        except (OSError, DatabaseError):
            self.session = None
            self.notice("Gagal menyimpan posisi musik lokal")

    def checkpoint_tick(self):
        self.checkpoint()
        if not self.session:
            self.checkpoint_timer = 0
        return bool(self.session)

    def finish_resume(self):
        gst = self.gst
        position, self.resume_position = self.resume_position, 0
        known, length = self.pipeline.query_duration(gst.Format.TIME)
        if not known or position < length:
            self.pipeline.seek_simple(gst.Format.TIME, gst.SeekFlags.FLUSH | gst.SeekFlags.ACCURATE, position)
        if self.status == "Buffering":
            self.status = ("Stopped" if self.pipeline.set_state(gst.State.PLAYING)
                           == gst.StateChangeReturn.FAILURE else "Playing")

    def close(self):
        if self.checkpoint_timer:
            self.glib.source_remove(self.checkpoint_timer)
            self.checkpoint_timer = 0
        self.checkpoint()
        self.stop()
        self.bus.disconnect(self.handler)
        self.bus.remove_signal_watch()

    def control(self, command):
        if command in MODE_ACTIONS:
            self.library.set_mode(command)
            self.changed()
            return
        gst = self.gst
        if command in ("Next", "Previous"):
            self.library.move(1 if command == "Next" else -1)
            self.load()
        if command == "Stop":
            self.stop()
            self.checkpoint(0)
        else:
            pause = command == "Pause" or (command == "PlayPause" and self.status in ("Playing", "Buffering"))
            result = self.pipeline.set_state(gst.State.PAUSED if pause or self.resume_position else gst.State.PLAYING)
            if result == gst.StateChangeReturn.FAILURE:
                self.stop()
                raise RuntimeError("Gagal membuka audio lokal")
            self.status = "Paused" if pause else ("Buffering" if self.resume_position else "Playing")
            if self.resume_position and result == gst.StateChangeReturn.SUCCESS:
                self.finish_resume()
            if pause:
                self.checkpoint()
        self.changed()

    def play(self, link, mode=None):
        self.library.select(link, mode)
        self.load()
        self.control("Play")

    def message(self, bus, msg):
        kind = self.gst.MessageType
        if msg.type == kind.ERROR:
            self.stop()
            self.notice("Gagal memutar audio. Periksa codec dan output.")
        elif msg.type == kind.EOS:
            if self.library.loop == "Track" or self.library.move(1):
                try:
                    self.load()
                    self.control("Play")
                    return
                except (OSError, RuntimeError):
                    self.stop()
                    self.notice("Lagu berikutnya tidak tersedia")
            else:
                self.stop()
                self.checkpoint(0)
        elif msg.type == kind.TAG:
            tags = msg.parse_tag()
            for name in ("title", "artist", "album"):
                ok, value = tags.get_string(name)
                if ok:
                    self.meta["xesam:" + name] = [value] if name == "artist" else value
        elif msg.type == kind.ASYNC_DONE:
            if self.resume_position and msg.src == self.pipeline:
                self.finish_resume()
            elif self.session and msg.src == self.pipeline:
                self.checkpoint()
        elif msg.type != kind.DURATION_CHANGED:
            return
        self.changed()

    def snapshot(self):
        fmt = self.gst.Format.TIME
        ok, position = self.pipeline.query_position(fmt)
        known, length = self.pipeline.query_duration(fmt)
        meta = dict(self.meta)
        if known:
            meta["mpris:length"] = length // 1000
        return {"PlaybackStatus": self.status, "Position": position // 1000 if ok else 0,
                "Metadata": meta, "Shuffle": self.library.order is not None,
                "LoopStatus": self.library.loop}
