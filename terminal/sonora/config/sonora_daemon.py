"""Single MPRIS, lyrics and PipeWire owner for all of this user's panels."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import socket
import sys
import time

from gi.repository import Gio, GLib, GLibUnix
import sonora
from sonora_ipc import (MODE_ACTIONS, NOT_RUNNING, REMOTE, config_value, encode,
                        performance_profile, playback_modes)
from sonora_wave import Wave

BUS_NAME = "org.mpris.MediaPlayer2.sonora"
OBJECT = "/org/mpris/MediaPlayer2"
READ = GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR
LYRIC_ENTRIES = 16
LYRIC_BYTES = 1 << 20


class JobCancellation:
    def __init__(self):
        self.cancellable = Gio.Cancellable()

    def is_set(self):
        return self.cancellable.is_cancelled()

    def cancel(self):
        self.cancellable.cancel()


class Client:
    def __init__(self, daemon, sock):
        self.daemon = daemon
        self.sock = sock
        self.buffer = bytearray()
        self.pending = bytearray()
        self.writer = 0
        self.width = 0
        self.wants_lyrics = True
        self.reader = GLibUnix.fd_add_full(0, sock.fileno(), READ, self.receive, None)

    def send(self, *message):
        # Never let a suspended terminal stall playback in another pane.
        if self.sock.fileno() < 0:
            return
        if self.pending and message[0] == "wave":
            return
        packet = encode(*message)
        if len(packet) > 4 * 1024 * 1024:
            if message[0] == "choices":
                packet = encode("choices", message[1], "Persempit pencarian", [])
            else:
                packet = encode("notice", "Data Sonora terlalu besar")
        if len(self.pending) + len(packet) > 4 * 1024 * 1024:
            self.close()
            return
        self.pending.extend(packet)
        if not self.writer and self.flush():
            self.writer = GLibUnix.fd_add_full(0, self.sock.fileno(), GLib.IO_OUT, self.flush, None)

    def flush(self, *_):
        try:
            del self.pending[:self.sock.send(self.pending)]
        except BlockingIOError:
            return True
        except OSError:
            self.close()
            return False
        if self.pending:
            return True
        self.writer = 0
        return False

    def receive(self, *_):
        try:
            data = self.sock.recv(8192)
            if not data or len(self.buffer) > 65536:
                self.close()
                return False
            self.buffer.extend(data)
            while b"\n" in self.buffer:
                line, _, self.buffer = self.buffer.partition(b"\n")
                self.daemon.command(self, *json.loads(line))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            self.close()
        return self.sock.fileno() >= 0

    def close(self):
        if self.sock.fileno() < 0:
            return
        GLib.source_remove(self.reader)
        if self.writer:
            GLib.source_remove(self.writer)
        self.sock.close()
        self.daemon.clients.discard(self)
        for job in ("choices", "play"):
            self.daemon.cancel((self, job))
        self.daemon.sync_lyrics()
        if not self.daemon.clients:
            self.daemon.idle_shutdown()


class Daemon:
    def __init__(self, listener):
        self.listener = listener
        self.loop = GLib.MainLoop()
        self.clients = set()
        self.jobs = {}
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.wave = Wave()
        self.wave_interval = performance_profile()[0]
        self.wave_timer = self.shutdown_timer = self.refresh_timer = self.lyric_timer = 0
        self.sleep_timer = 0
        self.track = self.lyrics = self.snapshot = None
        self.modes = None
        self.lyric_cache = OrderedDict()
        self.prefetch_lyrics = config_value("lyrics-prefetch").lower() == "on"
        self.listening = None
        if config_value("listening-stats") == "on":
            from sonora_stats import Listening
            self.listening = Listening()
        self.playing = False
        self.bus = self.backend = self.controls = None
        self.last_retry = -60.0
        self.retry_timer = 0
        GLibUnix.fd_add_full(0, listener.fileno(), READ, self.accept, None)
        for sig in (signal.SIGINT, signal.SIGTERM):
            GLibUnix.signal_add_full(0, sig, self.loop.quit)
        self.idle_shutdown()
        self.refresh()

    def idle_shutdown(self):
        if self.backend and self.backend.keep and self.backend.status in ("Playing", "Buffering"):
            if self.shutdown_timer:
                GLib.source_remove(self.shutdown_timer)
                self.shutdown_timer = 0
            return
        if not self.shutdown_timer:
            self.shutdown_timer = GLib.timeout_add(1200, self.loop.quit)

    def accept(self, *_):
        sock, _ = self.listener.accept()
        sock.setblocking(False)
        if self.shutdown_timer:
            GLib.source_remove(self.shutdown_timer)
            self.shutdown_timer = 0
        client = Client(self, sock)
        self.clients.add(client)
        client.send(*self.snapshot)
        client.send(*self.modes)
        if self.lyrics:
            client.send(*self.lyrics)
        else:
            self.sync_lyrics()
        return True

    def broadcast(self, *message):
        for client in self.clients.copy():
            client.send(*message)

    def start_local(self, client, folder, keep):
        if self.backend:
            if getattr(self.backend, "spotify", False) or str(self.backend.library.root) != folder:
                client.send("notice", "Folder lain sedang aktif")
                return False
            if keep:
                self.backend.keep = True
            return True
        if self.snapshot[1]:
            client.send("notice", "Tutup Sonora desktop sebelum memutar musik lokal")
            return False
        try:
            from sonora_local import Player
            self.backend = Player(folder, keep, self.changed,
                                  lambda msg: self.broadcast("notice", msg))
        except (ImportError, ValueError, OSError, RuntimeError, GLib.Error) as exc:
            client.send("notice", str(exc) if isinstance(exc, RuntimeError) else
                        "Periksa folder musik dan instalasi GStreamer")
            return False
        self.wave.local = True
        self.changed()
        return True

    def start_spotify(self, client, shared, keep):
        if self.backend:
            if getattr(self.backend, "shared", None) != shared:
                client.send("notice", "Sumber audio lain sedang aktif")
            elif keep:
                self.backend.keep = True
            return
        if self.snapshot[1]:
            client.send("notice", "Tutup Sonora desktop dahulu")
            return
        try:
            from sonora_soloist import Player
            self.backend = Player(shared, keep, self.changed,
                                  lambda msg: self.broadcast("notice", msg), self.spotify_failed)
        except (OSError, ImportError, ValueError, RuntimeError, GLib.Error) as exc:
            client.send("notice", str(exc) if isinstance(exc, RuntimeError) else "Periksa Soloist dan Soup 3")
            return
        self.wave.spotify_pid = self.backend.process.pid
        self.changed()

    def spotify_failed(self, message):
        player = self.backend
        self.broadcast("notice", message)
        self.stop_backend()
        self.changed()
        # One recovery attempt per minute, never in an unattended session.
        now = time.monotonic()
        if player.logged_in and self.clients and now - self.last_retry >= 60:
            self.last_retry = now
            self.retry_timer = GLib.timeout_add(800, self.reconnect, player.shared, player.keep)

    def reconnect(self, shared, keep):
        self.retry_timer = 0
        if self.clients and not self.backend and not self.snapshot[1]:
            self.start_spotify(next(iter(self.clients)), shared, keep)
        return False

    def stop_backend(self):
        if self.retry_timer:
            GLib.source_remove(self.retry_timer)
            self.retry_timer = 0
        if self.backend:
            if self.controls:
                self.controls.close()
                self.controls = None
            self.backend.close()
            self.backend = None
            self.cancel_lyrics()
            self.track = self.lyrics = None
            self.lyric_cache.clear()
            self.wave.stop()
            self.wave.local = False
            self.wave.spotify_pid = None

    def playback_control(self, action):
        if self.backend:
            self.backend.control(action)
        elif action in MODE_ACTIONS:
            _, source, shuffle, loop = self.modes
            if not self.bus or source != "desktop" or shuffle is None or loop is None:
                raise RuntimeError("Mode putar tidak tersedia")
            new_shuffle, new_loop = playback_modes(action, shuffle, loop)
            for name, signature, value, old in (("Shuffle", "b", new_shuffle, shuffle),
                                                ("LoopStatus", "s", new_loop, loop)):
                if value != old:
                    params = GLib.Variant("(ssv)", (sonora.PLAYER, name, GLib.Variant(signature, value)))
                    sonora.call(self.bus, "org.freedesktop.DBus.Properties", "Set", params)
        elif self.bus:
            sonora.call(self.bus, sonora.PLAYER, action)

    def clear_sleep(self):
        if self.sleep_timer:
            GLib.source_remove(self.sleep_timer)
            self.sleep_timer = 0

    def sleep(self, client, seconds):
        if not 0 <= seconds <= 86400:
            client.send("remote", False, "Timer menerima 0 sampai 86400 detik")
            return
        if seconds and not self.snapshot[1]:
            client.send("remote", False, NOT_RUNNING)
            return
        self.clear_sleep()
        if seconds:
            self.sleep_timer = GLib.timeout_add_seconds(seconds, self.sleep_elapsed)
        client.send("remote", True, {"sleep_seconds": seconds})

    def sleep_elapsed(self):
        self.sleep_timer = 0
        if not self.snapshot[1]:
            return False
        try:
            self.playback_control("Pause")
        except (GLib.Error, RuntimeError, OSError):
            self.broadcast("notice", "Timer gagal menjeda Sonora")
        else:
            self.broadcast("notice", "Timer menjeda Sonora")
        self.changed()
        return False

    def remote(self, client, action):
        if action not in REMOTE and action not in ("status", "diagnostics"):
            client.send("remote", False, "Perintah remote tidak dikenal")
            return
        if not (self.backend or self.snapshot[1]):
            client.send("remote", False, NOT_RUNNING)
            return
        if action == "diagnostics":
            if getattr(self.backend, "spotify", False):
                source = "spotify", self.backend.process.pid
            elif self.backend:
                source = "local", os.getpid()
            else:
                source = "desktop", None
            client.send("remote", True, source)
            return
        if action == "status":
            state = self.backend.snapshot() if self.backend else {
                "PlaybackStatus": self.snapshot[3], "Position": self.snapshot[4],
                "Metadata": self.snapshot[5], "Shuffle": self.modes[2], "LoopStatus": self.modes[3]}
            client.send("remote", True, state)
            return
        try:
            self.playback_control(REMOTE[action])
        except (GLib.Error, RuntimeError, OSError):
            client.send("remote", False, "Sonora tidak menerima perintah")
        else:
            client.send("remote", True, None)
        self.changed()

    def command(self, client, name, *args):
        if name == "remote" and len(args) == 1 and isinstance(args[0], str):
            self.remote(client, args[0])
        elif name == "sleep" and len(args) == 1 and type(args[0]) is int:
            self.sleep(client, args[0])
        elif name == "local":
            self.start_local(client, *args)
        elif name == "local-headless" and len(args) == 1 and isinstance(args[0], str):
            if self.start_local(client, args[0], True):
                if self.backend.status == "Playing":
                    client.send("remote", True, None)
                else:
                    self.remote(client, "play")
            else:
                client.send("remote", False, "Sesi lokal tidak dapat dimulai")
        elif name == "spotify" and len(args) == 2 and all(type(a) is bool for a in args):
            self.start_spotify(client, *args)
        elif name == "spotify-control" and self.backend and getattr(self.backend, "spotify", False):
            try:
                if args[0] in ("Forward", "Back", "Louder", "Quieter", "Shuffle", "Repeat"):
                    self.backend.control(args[0])
                elif args[0] == "Add" and len(args) == 2:
                    from sonora_soloist import URI
                    if URI.fullmatch(args[1]) and args[1].startswith("spotify:track:") and self.backend.active:
                        self.backend.send("add_to_queue", uri=args[1])
                        client.send("notice", "Permintaan antrean dikirim")
            except RuntimeError:
                client.send("notice", "Soloist belum aktif")
        elif name == "lyrics" and len(args) == 1 and type(args[0]) is bool:
            client.wants_lyrics = args[0]
            if client.wants_lyrics and self.lyrics:
                client.send(*self.lyrics)
            self.sync_lyrics()
        elif name == "wave":
            client.width = max(0, min(1024, int(args[0])))
            self.start_wave()
        elif name == "open":
            if self.backend and self.backend.status in ("Playing", "Buffering"):
                client.send("notice", "Jeda musik sebelum membuka Sonora")
                return
            self.stop_backend()
            self.changed()
            try:
                sonora.launch_sonora()
                client.send("notice", "Membuka Sonora…")
            except GLib.Error:
                client.send("notice", "Sonora gagal dibuka")
        elif name == "control" and len(args) == 1 and (
                args[0] in ("PlayPause", "Next", "Previous") or args[0] in MODE_ACTIONS):
            try:
                self.playback_control(args[0])
                self.changed()
            except (GLib.Error, RuntimeError, OSError):
                self.changed()
                client.send("notice", "Sonora tidak menerima perintah")
        elif name == "cancel":
            self.cancel((client, "choices"))
        elif name == "choices" and args[1] in ("song", "playlist"):
            choices = self.backend.choices if self.backend else sonora.choices
            self.submit((client, name), args[0], choices, *args[1:])
        elif name == "play" and len(args) in (2, 3):
            choice = sonora.Choice(**args[1])
            mode = args[2] if len(args) == 3 else None
            if mode is not None and (not self.backend or mode not in ("Sequential", "ShuffleOn")):
                client.send(name, args[0], "Mode playlist tidak tersedia", None)
                return
            if self.backend:
                try:
                    self.backend.play(choice.link, mode)
                except (RuntimeError, OSError, GLib.Error):
                    client.send(name, args[0], "Gagal memutar pilihan", None)
                    self.changed()
                else:
                    client.send(name, args[0], "", None)
            elif choice.link.startswith("file:"):
                client.send(name, args[0], "Sesi lokal sudah berakhir", None)
            else:
                self.submit((client, name), args[0], sonora.play, choice)

    def cancel(self, key):
        job = self.jobs.pop(key, None)
        if job:
            job[0].cancel()
            job[1].cancel()

    def submit(self, key, sequence, func, *args):
        self.cancel(key)
        stop = JobCancellation()
        task = self.pool.submit(func, *args, cancelled=stop)
        self.jobs[key] = stop, task
        task.add_done_callback(lambda job: GLib.idle_add(self.finished, key, sequence, job))

    def finished(self, key, sequence, task):
        if key not in self.jobs or self.jobs[key][1] is not task:
            return
        del self.jobs[key]
        client, name = key
        try:
            result = task.result()
        except Exception as exc:
            error = str(exc) if isinstance(exc, RuntimeError) else "Gagal membaca data Sonora"
            if name == "lyrics":
                self.lyrics = ("lyrics", {}, True)
                self.publish_lyrics()
                if self.lyrics_requested():
                    self.lyric_timer = GLib.timeout_add(15000, self.load_lyrics)
            else:
                client.send(name, sequence, error, None)
            return
        if name == "lyrics":
            rows = [{"text": row["text"], "start_ms": row.get("start_ms")}
                    for row in result.get("lines", [])]
            state = result.get("state")
            self.lyrics = ("lyrics", {"state": state, "lines": rows}, False)
            if result.get("cacheable") and getattr(self.backend, "spotify", False):
                self.cache_lyrics(self.track[-1], rows)
            self.publish_lyrics()
            if not rows and state in ("idle", "loading", "failed") and self.lyrics_requested():
                self.lyric_timer = GLib.timeout_add(2000 if state == "loading" else 10000,
                                                    self.load_lyrics)
        elif name == "choices":
            client.send(name, sequence, "", [vars(item) for item in result])
        elif name == "play":
            client.send(name, sequence, "", None)
            self.changed()

    def lyrics_requested(self):
        return bool(self.clients) and (
            self.prefetch_lyrics or any(client.wants_lyrics for client in self.clients))

    def publish_lyrics(self):
        for client in self.clients.copy():
            if client.wants_lyrics:
                client.send(*self.lyrics)

    def cancel_lyrics(self):
        self.cancel((None, "lyrics"))
        if self.lyric_timer:
            GLib.source_remove(self.lyric_timer)
            self.lyric_timer = 0

    def sync_lyrics(self):
        if not self.lyrics_requested():
            self.cancel_lyrics()
        elif (self.snapshot and self.snapshot[5] and not self.lyric_timer
              and (None, "lyrics") not in self.jobs
              and (not self.lyrics or self.lyrics[2]
                   or self.lyrics[1].get("state") in ("idle", "loading", "failed"))):
            self.lyric_timer = GLib.timeout_add(350, self.load_lyrics)

    def cache_lyrics(self, link, rows):
        size = len(encode(*self.lyrics))
        if size > LYRIC_BYTES:
            return
        self.lyric_cache.pop(link, None)
        self.lyric_cache[link] = self.lyrics, size, time.monotonic() + (3600 if rows else 300)
        total = sum(item[1] for item in self.lyric_cache.values())
        while len(self.lyric_cache) > LYRIC_ENTRIES or total > LYRIC_BYTES:
            _, (_, length, _) = self.lyric_cache.popitem(last=False)
            total -= length

    def load_lyrics(self):
        self.lyric_timer = 0
        if not self.lyrics_requested():
            return False
        link = self.track[-1]
        if getattr(self.backend, "spotify", False):
            cached = self.lyric_cache.pop(link, None)
            if cached and time.monotonic() < cached[2]:
                self.lyric_cache[link] = cached
                self.lyrics = cached[0]
                self.publish_lyrics()
                return False
        lyrics = self.backend.lyrics if self.backend else sonora.lyrics
        self.submit((None, "lyrics"), None, lyrics, link)
        return False

    def start_wave(self):
        if not self.wave_timer and self.playing and any(c.width for c in self.clients):
            self.wave_timer = GLib.timeout_add(self.wave_interval, self.spectrum)

    def spectrum(self):
        widths = {c.width for c in self.clients if c.width}
        if not widths or not self.playing:
            self.wave.stop()
            self.wave_timer = 0
            return False
        levels = self.wave.sample(widths)
        for client in self.clients.copy():
            if client.width:
                client.send("wave", client.width, levels.get(client.width, []))
        return True

    def changed(self, *_):
        if self.refresh_timer:
            GLib.source_remove(self.refresh_timer)
        self.refresh_timer = GLib.timeout_add(20, self.refresh)

    def connect_bus(self):
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            self.bus.set_exit_on_close(False)
            self.bus.connect("closed", self.changed)
        except GLib.Error:
            return
        for sender, interface, member, path, arg in [
                (BUS_NAME, "org.freedesktop.DBus.Properties", "PropertiesChanged", OBJECT, sonora.PLAYER),
                (BUS_NAME, sonora.PLAYER, "Seeked", OBJECT, None),
                ("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, BUS_NAME)]:
            self.bus.signal_subscribe(sender, interface, member, path, arg,
                                      Gio.DBusSignalFlags.NONE, self.changed)

    def record_listening(self, track=None):
        if not self.listening:
            return
        from sqlite3 import Error as DatabaseError
        if self.backend:
            source = "spotify" if getattr(self.backend, "spotify", False) else "local"
        else:
            source = "desktop"
        try:
            self.listening.update(source, track, self.playing and bool(track), time.monotonic())
        except (DatabaseError, OSError):
            self.listening = None
            self.broadcast("notice", "Statistik lokal gagal disimpan")

    def refresh(self):
        if not self.bus or self.bus.is_closed():
            self.connect_bus()
        state, note = sonora.get_status(self.bus)
        if self.backend and state is not None:
            self.stop_backend()
            self.broadcast("notice", "Beralih ke Sonora desktop")
        if self.backend:
            state, note = self.backend.snapshot(), getattr(self.backend, "note", "")
            if self.bus and not self.bus.is_closed():
                from sonora_mpris import Controls
                try:
                    if not self.controls or self.controls.bus != self.bus:
                        if self.controls:
                            self.controls.close()
                        self.controls = Controls(self.bus, self.backend)
                    self.controls.update(state)
                except GLib.Error:
                    pass  # local playback also works without a session bus
        if not self.clients:
            self.idle_shutdown()
        data = state or {}
        meta = data.get("Metadata", {})
        track = (meta.get("mpris:trackid"), meta.get("xesam:title"), meta.get("xesam:url") or "")
        self.playing = data.get("PlaybackStatus") == "Playing"
        if self.listening:
            self.record_listening(track[0] or track[-1])
        self.start_wave()
        snapshot = ("status", state is not None, note, data.get("PlaybackStatus", ""),
                    data.get("Position", 0), meta, time.monotonic())
        if not self.snapshot or self.playing or snapshot[:-1] != self.snapshot[:-1]:
            self.snapshot = snapshot
            self.broadcast(*snapshot)
        # Separate event keeps the legacy status tuple stable, including its timestamp.
        source = "desktop" if state is not None else None
        if self.backend:
            source = "spotify" if getattr(self.backend, "spotify", False) else "local"
        modes = ("modes", source, data.get("Shuffle"), data.get("LoopStatus"))
        if modes != self.modes:
            self.modes = modes
            self.broadcast(*modes)
        if track != self.track:
            if self.backend and self.track and track[0] != self.track[0] and not self.wave.spotify_pid:
                self.wave.stream_changed()
            self.track = track
            self.lyrics = None
            self.cancel_lyrics()
            self.sync_lyrics()
        # Signals trigger immediate updates. This timer corrects position drift
        # and recovers from players that omit PropertiesChanged or Seeked.
        self.refresh_timer = 0
        if note != NOT_RUNNING and (not self.backend or not self.bus or (self.playing and not self.wave.spotify_pid)):
            self.refresh_timer = GLib.timeout_add(2000 if self.playing else 5000, self.refresh)

    def run(self):
        try:
            self.loop.run()
        finally:
            self.record_listening()
            self.clear_sleep()
            for client in self.clients.copy():
                client.close()
            for key in list(self.jobs):
                self.cancel(key)
            self.stop_backend()
            self.wave.close()
            self.pool.shutdown(cancel_futures=True)


if __name__ == "__main__":
    with socket.socket(fileno=int(sys.argv[1])) as server:
        os.set_inheritable(int(sys.argv[2]), False)
        os.chdir("/")
        try:
            Daemon(server).run()
        finally:
            Path(server.getsockname()).unlink(missing_ok=True)
