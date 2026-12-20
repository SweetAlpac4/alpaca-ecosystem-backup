"""Optional, audio-only playback of a user-selected local music folder."""
import os
from pathlib import Path
import re

from sonora import Choice
from sonora_ipc import config_value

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
        self.queue = self.tracks
        self.index = 0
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

    def choices(self, mode, query, cancelled=None):
        items = self.playlists if mode == "playlist" else (
            self.tracks if query else self.queue[self.index + 1:])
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

    def select(self, link):
        item = self.known.get(link)
        if not item or item.is_symlink() or not item.is_file():
            raise RuntimeError("Berkas lokal tidak tersedia")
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
            self.queue, self.index = tracks, 0
        elif item in self.queue[self.index + 1:]:
            self.index = self.queue.index(item, self.index + 1)
        else:
            self.queue, self.index = self.tracks, self.tracks.index(item)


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
        try:
            self.load()
        except (OSError, RuntimeError):
            self.close()
            raise

    def load(self):
        self.stop()
        path = self.library.queue[self.library.index]
        if (path.is_symlink() or not path.is_file()
                or not path.resolve().is_relative_to(self.library.root)):
            raise RuntimeError("Berkas lokal tidak tersedia")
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
        self.status = "Stopped"

    def close(self):
        self.stop()
        self.bus.disconnect(self.handler)
        self.bus.remove_signal_watch()

    def control(self, command):
        gst = self.gst
        if command in ("Next", "Previous"):
            new = self.library.index + (1 if command == "Next" else -1)
            self.library.index = max(0, min(len(self.library.queue) - 1, new))
            self.load()
        if command == "Stop":
            self.stop()
        else:
            pause = command == "Pause" or (command == "PlayPause" and self.status == "Playing")
            result = self.pipeline.set_state(gst.State.PAUSED if pause else gst.State.PLAYING)
            if result == gst.StateChangeReturn.FAILURE:
                self.stop()
                raise RuntimeError("Gagal membuka audio lokal")
            self.status = "Paused" if pause else "Playing"
        self.changed()

    def play(self, link):
        self.library.select(link)
        self.load()
        self.control("Play")

    def message(self, bus, msg):
        kind = self.gst.MessageType
        if msg.type == kind.ERROR:
            self.stop()
            self.notice("Gagal memutar audio. Periksa codec dan output.")
        elif msg.type == kind.EOS:
            if self.library.index + 1 < len(self.library.queue):
                try:
                    self.control("Next")
                except (OSError, RuntimeError):
                    self.stop()
                    self.notice("Lagu berikutnya tidak tersedia")
            else:
                self.stop()
        elif msg.type == kind.TAG:
            tags = msg.parse_tag()
            for name in ("title", "artist", "album"):
                ok, value = tags.get_string(name)
                if ok:
                    self.meta["xesam:" + name] = [value] if name == "artist" else value
        elif msg.type not in (kind.ASYNC_DONE, kind.DURATION_CHANGED):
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
                "Metadata": meta}
