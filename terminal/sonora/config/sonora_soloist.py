"""Official Spotify Soloist 2.x. The player alone owns Spotify credentials and audio."""
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time

import gi
gi.require_version("Soup", "3.0")
from gi.repository import Gio, GLib, Soup

import sonora
from sonora_ipc import MODE_ACTIONS, config_value, playback_modes

FLATPAK = Path.home() / ".var/app" / sonora.APP_ID
ROOT = FLATPAK / "data/sonora"
URI = re.compile(r"spotify:(track|album|artist|playlist):([A-Za-z0-9]{22})")
LINK = re.compile(r"https://open\.spotify\.com/(?:intl-[a-z]+/)?(track|album|artist|playlist)/([A-Za-z0-9]{22})(?:\?[^ ]*)?")
IMAGE = re.compile(r"https://i\.scdn\.co/image/[A-Za-z0-9]+")
SIZES = ("small", "default", "large", "xlarge")
DEVICE = "Sonora Soloist"


def profile(shared):
    if shared:
        return ROOT / "soloist/soloist", ROOT / "accounts/spotify/soloist/data"
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    return Path.home() / ".local/bin/soloist", data / "alpaca-sonora/soloist"


def private(path, create=True):
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise RuntimeError("Direktori Soloist harus privat (0700)")
    return path


def audio_cache(root):
    """Resolve the Soloist-supported cache limit and optional private location."""
    size = os.getenv("SONORA_AUDIO_CACHE_MB") or config_value("audio-cache-mb")
    if size and size not in ("100", "128", "256", "512"):
        raise RuntimeError("Cache audio Soloist menerima 100, 128, 256 atau 512 MB")
    location = os.getenv("SONORA_AUDIO_CACHE_DIR") or config_value("audio-cache-dir", 4096)
    if not location:
        return root / "audio", size or "512"
    folder = Path(location).expanduser()
    if not folder.is_absolute():
        raise RuntimeError("Direktori cache audio harus berupa jalur absolut")
    return private(folder), size or "512"


def owns_listener(pid, port):
    """Never trust a leftover discovery file to identify a playback process."""
    address = f"0100007F:{port:04X}"
    proc = Path("/proc") / str(pid)
    try:
        sockets = set()
        for fd in (proc / "fd").iterdir():
            try:
                sockets.add(os.readlink(fd))
            except FileNotFoundError:
                continue
        with (proc / "net/tcp").open() as table:
            for line in table:
                fields = line.split()
                if fields[1] == address and fields[3] == "0A" and f"socket:[{fields[9]}]" in sockets:
                    return True
    except (OSError, IndexError):
        pass
    return False


def uri(text):
    match = LINK.fullmatch(text)
    if match:
        return "spotify:" + ":".join(match.groups())
    return text if URI.fullmatch(text) else None


def name(item):
    return item.get("decorations", {}).get("identity", {}).get("name", "")


def metadata(item):
    link = item.get("uri", "")
    if not URI.fullmatch(link):
        return {}, None
    details = item.get("decorations", {})
    album = details.get("parent", {}).get("entity", {})
    creators = [name(c.get("entity", {})) for c in details.get("creators", [])]
    art = details.get("visual_identity", {}).get("cover", [])
    covers = {c.get("size"): c["url"] for c in art if IMAGE.fullmatch(c.get("url", ""))}
    cover = next((covers[k] for k in reversed(SIZES) if k in covers), None)
    return {"xesam:title": name(item) or link, "xesam:url": link,
            "xesam:artist": list(filter(None, creators)), "xesam:album": name(album),
            "mpris:trackid": "/spotify/" + link.split(":")[-1],
            "mpris:length": int(details.get("playback", {}).get("duration_ms", 0))*1000}, cover


class Player:
    spotify = True
    # Pending requests never appear in snapshots. Only Soloist confirms modes.
    requested_modes = pending_playlist = None
    playlist_timer = 0

    def __init__(self, shared, keep, changed, notice, failed):
        self.shared, self.keep = shared, keep
        self.changed, self.notice, self.failed = changed, notice, failed
        self.closed = self.active = self.logged_in = False
        self.status, self.note = "Stopped", "Menghubungkan Soloist…"
        self.meta, self.upcoming = {}, ()
        self.shuffle, self.loop = False, "None"
        self.position = self.volume = 0
        self.stamp = time.monotonic()
        self.resume = False
        self.ws = self.art = self.cover = self.process = self.lock = self.request = None
        self.timer = self.watch = 0
        self.ws_handlers = ()
        self.session = Soup.Session(timeout=10)
        self.session.set_proxy_resolver(Gio.SimpleProxyResolver.new(None, None))
        self.cancel = Gio.Cancellable()
        self.cache = private(Path(os.getenv("XDG_CACHE_HOME") or Path.home()/".cache") / "alpaca-sonora")
        exe, data = profile(shared)
        if not exe.is_file() or not data.is_dir():
            raise RuntimeError("Soloist belum disiapkan")
        private(data, False)
        self.port = data / "ws.port"
        self.previous = self.port.stat().st_mtime_ns if self.port.exists() else 0
        try:
            self.lock = os.open(data, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # A running Flatpak can own this profile even before MPRIS appears.
            for path in Path("/proc").glob("[0-9]*/comm"):
                try:
                    if path.stat().st_uid == os.getuid() and path.read_text().strip() in ("soloist", "sonora"):
                        raise RuntimeError("Tutup Sonora dan Soloist dahulu")
                except OSError:
                    continue
            # One owner, one image, even following an unclean shutdown.
            for image in self.cache.glob("*.cover"):
                if image.stem.isalnum():
                    image.unlink(missing_ok=True)
            cache_path, cache_size = audio_cache(self.cache)
            env = dict(os.environ, PIPEWIRE_REMOTE="sonora-soloist-uses-pulseaudio")
            for key in ("DISPLAY", "WAYLAND_DISPLAY", "SOLOIST_API_KEY"):
                env.pop(key, None)
            self.process = subprocess.Popen(
                ["/usr/bin/setpriv", "--pdeathsig", "TERM", str(exe), "--data-dir", str(data),
                 "--cache-dir", str(cache_path), "--cache-size", cache_size,
                 "--device-name", DEVICE, "--ws", "127.0.0.1:0"],
                start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, env=env)
            self.watch = GLib.child_watch_add(GLib.PRIORITY_DEFAULT, self.process.pid, self.exited)
            self.timer = GLib.timeout_add(50, self.discover)
        except BaseException:
            self.close()
            raise

    def exited(self, pid, status):
        self.watch = 0
        self.process.returncode = os.waitstatus_to_exitcode(status)
        self.failed("Perbarui Soloist" if self.process.returncode == 10 else "Soloist berhenti")

    def discover(self):
        if time.monotonic() - self.stamp > 12:
            self.timer = 0
            self.failed("Soloist tidak merespons")
            return False
        try:
            if self.port.lstat().st_mtime_ns == self.previous or self.port.is_symlink():
                return True
            port = int(self.port.read_text())
            if not 1 <= port <= 65535 or not owns_listener(self.process.pid, port):
                return True
        except (OSError, ValueError):
            return True
        self.timer = 0
        msg = Soup.Message.new("GET", f"ws://127.0.0.1:{port}/")
        msg.add_flags(Soup.MessageFlags.NO_REDIRECT)
        self.session.websocket_connect_async(msg, None, None, GLib.PRIORITY_DEFAULT,
                                             self.cancel, self.connected)
        return False

    def connected(self, session, result):
        try:
            ws = session.websocket_connect_finish(result)
        except GLib.Error:
            if not self.closed:
                self.failed("WebSocket Soloist gagal")
            return
        if self.closed:
            ws.close(1000, None)
            return
        self.ws = ws
        ws.set_max_incoming_payload_size(2 << 20)
        self.ws_handlers = (ws.connect("message", self.message),
                            ws.connect("closed", self.disconnected))

    def disconnected(self, *_):
        if not self.closed:
            self.failed("Soloist terputus")

    def send(self, command, **params):
        if not self.ws or not self.logged_in or self.ws.get_state() != Soup.WebsocketState.OPEN:
            raise RuntimeError("Soloist belum tersambung")
        self.ws.send_text(json.dumps(dict(type="command", command=command, **params)))

    def message(self, ws, kind, data):
        if self.closed:
            return
        try:
            self.event(json.loads(data.get_data()))
        except (ValueError, TypeError, AttributeError, KeyError, RuntimeError, OverflowError):
            self.notice("Respons Soloist tidak didukung")

    def event(self, msg):
        kind = msg["type"]
        if kind == "error":
            self.resume = False
            self.cancel_modes()
            self.notice("Perintah ditolak Soloist")
            return
        if kind == "auth_state":
            self.logged_in = msg.get("logged_in") is True
            self.note = "Spasi untuk putar atau / untuk URI" if self.logged_in else "Pilih Sonora Soloist di Spotify"
        if kind in ("auth_state", "device_changed", "playback_state"):
            was_active = self.active
            self.active = self.logged_in and msg.get("is_active", self.active) is True
            if not self.active:
                self.shuffle, self.loop = False, "None"
                if was_active or not self.logged_in:
                    self.cancel_modes()
                self.meta, self.upcoming, self.status = {}, (), "Stopped"
                self.position = 0
                self.set_cover(None)
            elif not was_active:
                if kind != "playback_state":
                    self.send("get_state")
                self.send("get_queue", limit=100)
                if self.resume:
                    self.resume = False
                    self.send("play")
        # Inactive Soloist may report another device. Never expose it as local playback.
        if not self.active:
            if kind in ("auth_state", "device_changed", "playback_state"):
                self.changed()
            return
        if kind == "queue_changed":
            choices = []
            for entry in msg["upcoming"][:100]:
                meta, _ = metadata(entry.get("item") or {})
                if meta:
                    choices.append(sonora.Choice(meta["xesam:title"], ", ".join(meta["xesam:artist"]),
                                                 meta["xesam:url"]))
            self.upcoming = tuple(choices)
            return
        if kind in ("track_changed", "playback_state"):
            self.meta, cover = metadata(msg.get("item") or {})
            self.set_cover(cover)
            self.position = 0
            self.stamp = time.monotonic()
        if "position" in msg:
            anchor = msg["position"] or {}
            self.position = max(0, int(anchor.get("position_ms", 0))*1000)
            self.stamp = time.monotonic()
        if "status" in msg:
            self.position = self.current()
            self.stamp = time.monotonic()
            self.status = {"playing": "Playing", "paused": "Paused",
                           "buffering": "Buffering"}.get(msg["status"], "Stopped")
        if "volume" in msg:
            self.volume = int(msg["volume"])
        if "options" in msg:
            options = msg["options"] or {}
            self.shuffle = options.get("shuffle") is True
            self.loop = {"context": "Playlist", "track": "Track"}.get(options.get("repeat"), "None")
            if self.requested_modes and self.requested_modes[:2] == (self.shuffle, self.loop):
                self.requested_modes = None
        if self.pending_playlist:
            link, mode = self.pending_playlist
            if kind == "context_changed" or (kind == "command_result" and msg.get("command") == "play"):
                self.send("get_state")
            elif kind == "playback_state" and (msg.get("context") or {}).get("uri") == link:
                self.cancel_modes()
                self.set_modes(mode == "ShuffleOn", "None")
        self.changed()

    def set_cover(self, url):
        if url == self.cover:
            if self.art:
                self.meta["mpris:artUrl"] = self.art.as_uri()
            return
        if self.request:
            self.request.cancel()
            self.request = None
        self.cover = url
        if self.art:
            try:
                self.art.unlink(missing_ok=True)
            except OSError:
                pass
            self.art = None
        if url:
            from sonora_catalog import fetch_cover
            fetch_cover(self, url)

    def current(self):
        elapsed = time.monotonic()-self.stamp if self.status == "Playing" else 0
        return self.position + int(elapsed*1e6)

    def snapshot(self):
        return {"PlaybackStatus": self.status, "Position": self.current(), "Metadata": dict(self.meta),
                "Shuffle": self.shuffle, "LoopStatus": self.loop}

    def lyrics(self, link, cancelled=None):
        # The standalone profile never opens Flatpak storage.
        from sonora_catalog import cached_lyrics, independent_lyrics
        if self.shared:
            cached = cached_lyrics(link)
            if cached["lines"]:
                return dict(cached, cacheable=True)
        return independent_lyrics(dict(self.meta), link, cancelled)

    def choices(self, mode, query, cancelled=None):
        if not query and mode == "song":
            return self.upcoming
        link = uri(query)
        if link:
            return [sonora.Choice(link, "Spotify", link)]
        from sonora_catalog import choices
        return choices(mode, query, cancelled)

    def cancel_modes(self):
        self.requested_modes = self.pending_playlist = None
        if self.playlist_timer:
            GLib.source_remove(self.playlist_timer)
            self.playlist_timer = 0

    def playlist_timeout(self):
        self.playlist_timer = 0
        self.pending_playlist = None
        self.notice("Mode playlist belum dikonfirmasi Spotify")
        return False

    def play(self, link, mode=None):
        if not URI.fullmatch(link):
            raise RuntimeError("URI Spotify tidak valid")
        if mode is not None and (mode not in ("ShuffleOn", "Sequential")
                                 or not link.startswith("spotify:playlist:")):
            raise RuntimeError("Pilih playlist untuk mengatur urutan")
        self.cancel_modes()
        self.resume = False
        self.send("play", uri=link)
        if mode:
            # Never apply a picker action to the previous playlist while loading.
            self.pending_playlist = link, mode
            self.playlist_timer = GLib.timeout_add_seconds(10, self.playlist_timeout)

    def mode_target(self):
        # A second R can arrive before the first options_changed round trip.
        if self.requested_modes and time.monotonic() < self.requested_modes[2]:
            return self.requested_modes[:2]
        return self.shuffle, self.loop

    def set_modes(self, shuffle, loop):
        old_shuffle, old_loop = self.mode_target()
        if shuffle != old_shuffle:
            self.send("set_shuffle", enabled=shuffle)
        if loop != old_loop:
            # Soloist has separate flags. Disable the competing flag first.
            if loop == "Track":
                self.send("set_repeat_context", enabled=False)
                self.send("set_repeat_track", enabled=True)
            else:
                self.send("set_repeat_track", enabled=False)
                self.send("set_repeat_context", enabled=loop == "Playlist")
        if (shuffle, loop) != (old_shuffle, old_loop):
            self.requested_modes = shuffle, loop, time.monotonic() + 2

    def control(self, cmd):
        if not self.active:
            if cmd not in ("PlayPause", "Play"):
                raise RuntimeError("Soloist belum aktif")
            self.send("activate")
            self.resume = True
            return
        if cmd == "PlayPause":
            cmd = "Pause" if self.status == "Playing" else "Play"
        if cmd in ("Back", "Forward"):
            pos = self.current()//1000 + (10000 if cmd == "Forward" else -10000)
            self.send("seek", position_ms=max(0, min(pos, self.meta.get("mpris:length", 0)//1000)))
        elif cmd in ("Louder", "Quieter"):
            self.send("set_volume", volume=max(0, min(100, self.volume+(5 if cmd == "Louder" else -5))))
        elif cmd in MODE_ACTIONS:
            if self.pending_playlist:
                self.cancel_modes()
            self.set_modes(*playback_modes(cmd, *self.mode_target()))
        else:
            self.send({"Play":"play", "Pause":"pause", "Stop":"pause",
                       "Next":"skip_next", "Previous":"skip_prev"}[cmd])

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.cancel_modes()
        self.cancel.cancel()
        for timer in (self.timer, self.watch):
            if timer:
                GLib.source_remove(timer)
        if self.ws:
            ws, self.ws = self.ws, None
            for handler in self.ws_handlers:
                ws.disconnect(handler)
            self.ws_handlers = ()
            if ws.get_state() == Soup.WebsocketState.OPEN:
                ws.close(1000, None)
        self.upcoming = ()
        self.set_cover(None)
        self.session.abort()
        self.session = None
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.lock is not None:
            os.close(self.lock)
