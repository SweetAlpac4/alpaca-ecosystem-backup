"""No live credentials, provider traffic or audio changes are needed for this suite."""
import json
import os
from pathlib import Path
import runpy
import socket
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1] / "terminal/sonora"
sys.path.insert(0, str(ROOT / "config"))
try:
    import sonora_soloist as solo
    import sonora_oauth as oauth
    import sonora_catalog as catalog
except (ImportError, ValueError) as error:
    raise unittest.SkipTest("Requires PyGObject with Soup 3") from error

TRACK = "spotify:track:" + "A"*22
ALBUM = "spotify:album:" + "B"*22
PLAYLIST = "spotify:playlist:" + "C"*22
ARTIST = "spotify:artist:" + "D"*22


def item():
    return dict(uri=TRACK, decorations=dict(
        identity=dict(name="Test"), playback=dict(duration_ms=180000),
        creators=[dict(entity=dict(decorations=dict(identity=dict(name="Artist"))))],
        parent=dict(entity=dict(decorations=dict(identity=dict(name="Record")))),
        visual_identity=dict(cover=[dict(size=size, url="https://i.scdn.co/image/"+size)
                                    for size in ("default", "xlarge", "small")])))


class Soloist(unittest.TestCase):
    def test_lyrics_opt_in_network_boundaries(self):
        import threading
        self.player.shared = False
        self.player.meta = {"xesam:url": TRACK, "xesam:title": "Test", "xesam:artist": ["Artist"],
                            "xesam:album": "Album", "mpris:length": 123000000}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), \
                patch("http.client.HTTPSConnection") as https, patch.object(catalog, "_retry_after", 0):
            source = Path(tmp)/"alpaca-sonora/lyrics"
            source.parent.mkdir()
            self.assertFalse(self.player.lyrics(TRACK)["lines"])
            source.write_text("lrclib")
            cancel = threading.Event()
            cancel.set()
            self.assertFalse(self.player.lyrics(TRACK, cancel)["lines"])
            self.assertFalse(self.player.lyrics(ALBUM)["lines"])
            https.assert_not_called()
            conn = https.return_value
            response = conn.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.headers.get_content_type.return_value = "application/json"
            response.read.return_value = b'{"syncedLyrics":"[00:03.25]test"}'
            self.assertEqual(self.player.lyrics(TRACK)["lines"], [dict(start_ms=3250, text="test")])
            https.assert_called_once_with("lrclib.net", timeout=5)
            conn.request.assert_called_once_with("GET",
                "/api/get?track_name=Test&artist_name=Artist&album_name=Album&duration=123",
                headers={"User-Agent": "Alpaca-Sonora/1.0"})
            response.read.return_value = b"x" * 524289
            self.assertFalse(self.player.lyrics(TRACK)["lines"])
            response.status = 429
            response.getheader.return_value = "120"
            self.assertFalse(self.player.lyrics(TRACK)["lines"])
            self.assertFalse(self.player.lyrics(TRACK)["lines"])
            self.assertEqual(https.call_count, 3)

    def test_cancel_interrupts_an_established_lyrics_socket(self):
        from threading import Event, Thread
        from sonora_daemon import JobCancellation

        cancellation = JobCancellation()
        meta = {"xesam:url": TRACK, "xesam:title": "Test", "xesam:artist": ["Artist"],
                "xesam:album": "Album", "mpris:length": 123000000}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), \
                patch("http.client.HTTPSConnection") as https, patch.object(catalog, "_retry_after", 0):
            source = Path(tmp) / "alpaca-sonora/lyrics"
            source.parent.mkdir()
            source.write_text("lrclib")
            listener, peer = socket.socketpair()
            waiting = Event()
            replies = []
            with listener, peer:
                listener.settimeout(2)
                connection = https.return_value
                connection.sock = listener

                def get_response():
                    waiting.set()
                    if not listener.recv(1):
                        raise ConnectionError("fixture socket closed")

                connection.getresponse.side_effect = get_response
                worker = Thread(target=lambda: replies.append(catalog.independent_lyrics(
                    meta, TRACK, cancellation)))
                worker.start()
                try:
                    self.assertTrue(waiting.wait(1))
                finally:
                    cancellation.cancel()
                    worker.join(.75)
                self.assertFalse(worker.is_alive())
                self.assertEqual(replies, [{"state": "ready", "lines": []}])

    def setUp(self):
        p = self.player = solo.Player.__new__(solo.Player)
        p.status, p.position, p.meta, p.upcoming = "Stopped", 0, {}, []
        p.stamp, p.volume = 0, 42
        p.active = p.logged_in = p.resume = False
        p.changed, p.send, p.notice, p.set_cover = Mock(), Mock(), Mock(), Mock()
        p.event(dict(type="auth_state", logged_in=True, is_active=False))

    def test_ignore_remote_device(self):
        p = self.player
        p.event(dict(type="playback_state", item=item(), is_active=False, status="playing"))
        self.assertFalse(p.snapshot()["Metadata"])
        self.assertEqual(p.status, "Stopped")
        with self.assertRaises(RuntimeError):
            p.control("Next")
        p.control("PlayPause")
        p.send.assert_called_once_with("activate")
        p.event(dict(type="device_changed", is_active=True))
        p.send.assert_called_with("play")
        p.event(dict(type="playback_changed", status="playing"))
        self.assertEqual(p.status, "Playing")
        p.event(dict(type="device_changed", is_active=False))
        self.assertEqual(p.status, "Stopped")

    def test_local_events_and_controls(self):
        p = self.player
        p.event(dict(type="playback_state", item=item(), is_active=True, status="paused",
                     position=dict(position_ms=3000), options=dict(repeat="off", shuffle=False)))
        self.assertEqual(p.snapshot()["Position"], 3000000)
        self.assertEqual(p.meta["xesam:artist"], ["Artist"])
        self.assertEqual(p.meta["xesam:album"], "Record")
        p.set_cover.assert_called_with("https://i.scdn.co/image/xlarge")
        for action, cmd, args in (("PlayPause", "play", {}), ("Pause", "pause", {}),
                                 ("Next", "skip_next", {}), ("Previous", "skip_prev", {}),
                                 ("Back", "seek", {"position_ms": 0}),
                                 ("Forward", "seek", {"position_ms": 13000}),
                                 ("Louder", "set_volume", {"volume": 47}),
                                 ("Quieter", "set_volume", {"volume": 37}),
                                 ("Shuffle", "set_shuffle", {"enabled": True}),
                                 ("Repeat", "set_repeat_context", {"enabled": True})):
            p.control(action)
            p.send.assert_called_with(cmd, **args)
        p.event(dict(type="queue_changed", upcoming=[dict(item=item())]*150))
        self.assertEqual(len(p.choices("song", "")), 100)
        p.play(p.choices("song", "")[0].link)
        p.send.assert_called_with("play", uri=TRACK)
        with self.assertRaises(RuntimeError):
            p.play("file:///etc/hosts")

    def test_modes_wait_for_confirmation_and_repeat_handles_fast_input(self):
        p = self.player
        p.event(dict(type="playback_state", is_active=True, status="paused", item=item(),
                     options=dict(shuffle=True, repeat="off")))
        p.send.reset_mock()
        p.control("Repeat")
        p.control("Repeat")
        self.assertEqual(p.send.call_args_list, [
            call("set_repeat_track", enabled=False), call("set_repeat_context", enabled=True),
            call("set_repeat_context", enabled=False), call("set_repeat_track", enabled=True)])
        self.assertEqual(p.snapshot()["LoopStatus"], "None")
        p.event(dict(type="options_changed", options=dict(shuffle=True, repeat="track")))
        self.assertEqual(p.snapshot()["LoopStatus"], "Track")
        self.assertTrue(p.snapshot()["Shuffle"])
        p.send.reset_mock()
        p.control("Sequential")
        self.assertEqual(p.send.call_args_list, [
            call("set_shuffle", enabled=False), call("set_repeat_track", enabled=False),
            call("set_repeat_context", enabled=False)])
        self.assertEqual(p.status, "Paused")
        p.event(dict(type="device_changed", is_active=False))
        self.assertFalse(p.snapshot()["Shuffle"])
        self.assertEqual(p.snapshot()["LoopStatus"], "None")
        self.assertIsNone(p.requested_modes)

    def test_playlist_mode_is_scoped_to_confirmed_context(self):
        p = self.player
        with patch.object(solo.GLib, "timeout_add_seconds", return_value=42), \
                patch.object(solo.GLib, "source_remove") as remove:
            p.play(PLAYLIST, "ShuffleOn")
            p.send.assert_called_with("play", uri=PLAYLIST)
            p.event(dict(type="playback_state", is_active=True, context=dict(uri=ALBUM)))
            p.event(dict(type="context_changed", context=dict(uri=PLAYLIST)))
            p.send.assert_called_with("get_state")
            self.assertNotIn(call("set_shuffle", enabled=True), p.send.call_args_list)
            p.event(dict(type="playback_state", is_active=True, context=dict(uri=PLAYLIST),
                         options=dict(shuffle=False, repeat="track")))
            remove.assert_called_once_with(42)
            self.assertEqual(p.send.call_args_list[-3:], [
                call("set_shuffle", enabled=True), call("set_repeat_track", enabled=False),
                call("set_repeat_context", enabled=False)])
            self.assertIsNone(p.pending_playlist)
            p.play(PLAYLIST, "Sequential")
            p.play(TRACK)
            self.assertIsNone(p.pending_playlist)
            p.play(PLAYLIST, "Sequential")
            self.assertFalse(p.playlist_timeout())
            self.assertIsNone(p.pending_playlist)
            p.notice.assert_called_once()
            with self.assertRaises(RuntimeError):
                p.play(TRACK, "ShuffleOn")

    def test_queue_drops_unused_provider_payload(self):
        import weakref

        class Detail:
            pass

        player = self.player
        player.active = True
        detail = Detail()
        ref = weakref.ref(detail)
        player.event(dict(type="queue_changed", upcoming=[dict(item=dict(item(), detail=detail))]))
        del detail
        self.assertIsNone(ref())
        self.assertEqual(player.choices("song", "")[0].link, TRACK)

    def test_links_and_image_host(self):
        self.assertEqual(solo.uri("https://open.spotify.com/track/"+"A"*22+"?si=ignored"), TRACK)
        self.assertIsNone(solo.uri("https://invalid.example/track/"+"A"*22))
        self.assertIsNone(solo.uri("spotify:track:incomplete"))
        bad = item()
        bad["decorations"]["visual_identity"]["cover"] = [
            dict(size="large", url="https://i.scdn.co.evil.invalid/image/X")]
        self.assertIsNone(solo.metadata(bad)[1])

    def test_ws_listener_must_belong_to_child(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            port = server.getsockname()[1]
            self.assertTrue(solo.owns_listener(os.getpid(), port))
            self.assertFalse(solo.owns_listener(os.getppid(), port))

    def test_audio_cache_size_and_private_location(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp,
                SONORA_AUDIO_CACHE_MB="", SONORA_AUDIO_CACHE_DIR=""):
            root = Path(tmp)
            self.assertEqual(solo.audio_cache(root), (root / "audio", "512"))
            with patch.dict(os.environ, SONORA_AUDIO_CACHE_MB="64"):
                with self.assertRaisesRegex(RuntimeError, "100"):
                    solo.audio_cache(root)
            with patch.dict(os.environ, SONORA_AUDIO_CACHE_MB="128",
                            SONORA_AUDIO_CACHE_DIR=str(root / "audio-custom")):
                folder, size = solo.audio_cache(root)
                self.assertEqual((folder.name, size), ("audio-custom", "128"))
                self.assertEqual(folder.stat().st_mode & 0o777, 0o700)

    def test_profile_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            path = solo.private(home/"data")
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)
            (home/"alias").symlink_to(path)
            with self.assertRaises(RuntimeError):
                solo.private(home/"alias")
            path.chmod(0o755)
            with self.assertRaises(RuntimeError):
                solo.private(path)

    def test_private_profile_does_not_use_desktop_lyrics(self):
        self.player.shared = False
        with patch.object(catalog, "cached_lyrics") as lookup:
            self.assertEqual(self.player.lyrics(TRACK)["lines"], [])
            lookup.assert_not_called()

    def test_cached_lyrics_timing_and_romanization(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(catalog, "FLATPAK", Path(tmp)):
            path = Path(tmp)/"cache/sonora/cache.sqlite"
            path.parent.mkdir(parents=True)
            row = dict(start=dict(secs=1, nanos=240000000), text="Original",
                       romanized=dict(text="Test"))
            data = dict(hits=[dict(lyrics=dict(Synced=dict(lines=[row])))])
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE lyrics (key TEXT, value TEXT)")
            db.execute("INSERT INTO lyrics VALUES (?, ?)", ("spotify:"+"A"*22+":lyrics", json.dumps(data)))
            db.commit()
            db.close()
            before = path.read_bytes()
            self.assertEqual(catalog.cached_lyrics(TRACK)["lines"], [dict(text="Test", start_ms=1240)])
            self.assertEqual(path.read_bytes(), before)

    def test_desktop_spacing_ignores_an_oversized_cache_record(self):
        from contextlib import closing
        from sonora import APP_ID, _cached_lines
        track_id = "A" * 22
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            path = Path(tmp) / ".var/app" / APP_ID / "cache/sonora/cache.sqlite"
            path.parent.mkdir(parents=True)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE lyrics (key TEXT, value TEXT)")
                hit = dict(lyrics=dict(Synced=dict(lines=[dict(text="One line")])))
                key = f"spotify:{track_id}:lyrics"
                db.execute("INSERT INTO lyrics VALUES (?, ?)", (key, json.dumps(dict(hits=[hit]))))
                db.commit()
                self.assertEqual(list(_cached_lines(track_id)), ["One line"])
                db.execute("UPDATE lyrics SET value=?", (json.dumps(dict(hits=[hit], ignored="x" * (1 << 20))),))
                db.commit()
                self.assertEqual(list(_cached_lines(track_id)), [])

    def test_keep_playing_cli(self):
        import curses
        with patch.object(sys, "path", sys.path.copy()), patch.object(curses, "wrapper"), \
                patch("signal.signal"), patch.object(
                sys, "argv", ["spotify-panel", "--spotify-sonora", "--keep-playing"]):
            state = runpy.run_path(str(ROOT/"bin/spotify-panel"), run_name="__main__")
            self.assertEqual(state["spotify"], "sonora")
            self.assertTrue(state["keep_playing"])

    def test_spectrum_filters_process_id(self):
        from sonora_wave import _sonora_serial
        nodes = [dict(type="PipeWire:Interface:Node", info=dict(state="running", props={
            "media.class": "Stream/Output/Audio", "application.process.binary": "soloist",
            "application.process.id": str(pid), "object.serial": pid+100})) for pid in (1, 2)]
        with patch("sonora_wave.subprocess.run", return_value=Mock(stdout=json.dumps(nodes))):
            self.assertEqual(_sonora_serial(spotify_pid=2), 102)
            self.assertIsNone(_sonora_serial(spotify_pid=3))


class Catalog(unittest.TestCase):
    def test_artist_page_limit(self):
        with patch.object(oauth, "access", return_value="fixture"), patch.object(
                oauth, "request", side_effect=[dict(items=[], next="ignored"), dict(items=[])]) as request:
            oauth.catalog("song", ">"+ARTIST)
            self.assertEqual([c.args[0].split("?")[1] for c in request.call_args_list],
                             ["limit=10&offset=0", "limit=10&offset=10"])

    def test_jukebox_pkce(self):
        server = Mock(code=None)
        def callback():
            server.code = "fixture"
        server.handle_request.side_effect = callback
        result = dict(scope="playlist-read-private playlist-read-collaborative", refresh_token="fixture")
        with patch.object(oauth, "HTTPServer") as http, patch("webbrowser.open") as browser, \
                patch.object(oauth, "request", return_value=result) as exchange, \
                patch.object(oauth, "vault") as vault, patch("builtins.print"):
            http.return_value.__enter__.return_value = server
            oauth.login(jukebox=True, client="a"*32)
            http.assert_called_once_with(("127.0.0.1", 4389), oauth.Callback)
            self.assertNotIn("a"*32, browser.call_args.args[0])
            fields = oauth.parse_qs(oauth.urlsplit(server.authorize).query)
            self.assertEqual(fields["redirect_uri"], ["http://127.0.0.1:4389/callback"])
            self.assertEqual(set(fields["scope"][0].split()), set(result["scope"].split()))
            self.assertEqual(fields["code_challenge_method"], ["S256"])
            self.assertEqual(exchange.call_args.args[1]["redirect_uri"], fields["redirect_uri"][0])
            vault.assert_called_once_with("a"*32, "fixture")
            vault.reset_mock()
            result["scope"] = "playlist-read-private"
            server.code = None
            with self.assertRaises(SystemExit):
                oauth.login(jukebox=True, client="a"*32)
            vault.assert_not_called()

    @patch.object(oauth, "access", return_value="fixture")
    @patch.object(oauth, "request")
    def test_read_only_catalog(self, request, access):
        row = dict(uri=TRACK, name="Test")
        for query, resource in ((">"+ALBUM, "tracks"), (">"+ARTIST, "albums"), (">"+PLAYLIST, "items")):
            request.return_value = dict(items=[dict(item=row) if resource == "items" else row])
            self.assertEqual(oauth.catalog("song", query)[0].link, TRACK)
            self.assertIn("/"+resource+"?", request.call_args.args[0])
        request.return_value = dict(tracks=dict(items=[row]))
        self.assertEqual(oauth.catalog("song", "test")[0].title, "Test")
        request.side_effect = [dict(items=[row], next="https://bad.invalid"), dict(items=[row])]
        self.assertEqual(len(oauth.catalog("playlist", "")), 2)
        self.assertTrue(all(c.args[0].startswith(oauth.API) for c in request.call_args_list))

    def test_refresh_rotation(self):
        result = dict(access_token="fixture", expires_in=3600, refresh_token="next")
        with patch.object(oauth, "_access", None), patch.object(oauth, "vault", return_value=(
                "client", "old")) as vault, patch.object(oauth, "request", return_value=result) as request:
            self.assertEqual(oauth.access(), oauth.access())
            request.assert_called_once()
            vault.assert_called_with("client", "next")

    def test_callback_checks_nonce_and_loopback_host(self):
        from types import SimpleNamespace
        for state, host, allowed in [("wrong", "127.0.0.1:8989", False),
                                     ("ok", "localhost:8989", False),
                                     ("ok", "127.0.0.1:8989", True)]:
            receiver = Mock(server=SimpleNamespace(nonce="ok", code=None, start_path="/begin",
                                                   redirect=oauth.urlsplit(oauth.REDIRECT)),
                            path="/login?code=fixture&state="+state, headers={"Host": host})
            oauth.Callback.do_GET(receiver)
            self.assertEqual(receiver.server.code == "fixture", allowed)


class Lifecycle(unittest.TestCase):
    def test_lyrics_follow_last_interested_client(self):
        from sonora_daemon import Daemon
        daemon = Daemon.__new__(Daemon)
        client = Mock(wants_lyrics=False)
        daemon.clients = {client}
        daemon.snapshot = ("status", True, "", "Playing", 0, {"xesam:title": "test"})
        daemon.jobs = {}
        daemon.prefetch_lyrics = False
        daemon.lyrics = None
        daemon.lyric_timer = 0
        with patch("sonora_daemon.GLib.timeout_add", return_value=3) as timer, \
                patch("sonora_daemon.GLib.source_remove") as remove:
            daemon.sync_lyrics()
            timer.assert_not_called()
            daemon.command(client, "lyrics", True)
            daemon.command(client, "lyrics", True)
            timer.assert_called_once_with(350, daemon.load_lyrics)
            daemon.command(client, "lyrics", False)
            remove.assert_called_once_with(3)

    def test_lyrics_cache_is_bounded_and_negative_entries_expire_first(self):
        from collections import OrderedDict
        from sonora_daemon import Daemon, LYRIC_ENTRIES
        daemon = Daemon.__new__(Daemon)
        daemon.lyric_cache = OrderedDict()
        daemon.lyrics = ("lyrics", {"lines": []}, False)
        with patch("sonora_daemon.time.monotonic", return_value=100):
            for key in range(LYRIC_ENTRIES + 1):
                daemon.cache_lyrics(str(key), [])
            daemon.cache_lyrics("positive", ["line"])
        self.assertEqual(len(daemon.lyric_cache), LYRIC_ENTRIES)
        self.assertNotIn("0", daemon.lyric_cache)
        self.assertEqual(daemon.lyric_cache["2"][2], 400)
        self.assertEqual(daemon.lyric_cache["positive"][2], 3700)

    def test_close_releases_websocket_handlers_and_aborts_session(self):
        from gi.repository import Soup
        player = solo.Player.__new__(solo.Player)
        player.closed = False
        player.timer = player.watch = 0
        player.cancel, player.set_cover = Mock(), Mock()
        player.lock = player.process = None
        session = player.session = Mock()
        ws = session.websocket_connect_finish.return_value
        ws.get_state.return_value = Soup.WebsocketState.OPEN
        ws.connect.side_effect = [7, 8]
        player.connected(session, None)
        player.close()
        player.close()
        self.assertIsNone(player.ws)
        self.assertIsNone(player.session)
        self.assertEqual([call.args[0] for call in ws.disconnect.call_args_list], [7, 8])
        ws.close.assert_called_once_with(1000, None)
        session.abort.assert_called_once_with()

    def test_reuse_live_shared_player(self):
        from sonora_daemon import Daemon
        daemon = Mock(backend=Mock(shared=True, keep=False))
        player = daemon.backend
        with patch.object(solo, "Player") as launch:
            Daemon.start_spotify(daemon, Mock(), True, True)
            self.assertTrue(player.keep)
            self.assertIs(daemon.backend, player)
            launch.assert_not_called()

    def test_dont_start_when_desktop_is_online(self):
        from sonora_daemon import Daemon
        daemon = Mock(backend=None, snapshot=("status", True))
        client = Mock()
        with patch.object(solo, "Player") as launch:
            Daemon.start_spotify(daemon, client, True, False)
            launch.assert_not_called()
            client.send.assert_called_once()

    def test_profile_is_opt_in_and_local_wins(self):
        import curses
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), \
                patch.object(sys, "path", sys.path.copy()), patch.object(curses, "wrapper"), \
                patch("signal.signal"):
            def launch(*args):
                with patch.object(sys, "argv", ["spotify-panel", *args]):
                    return runpy.run_path(str(ROOT/"bin/spotify-panel"), run_name="__main__")
            self.assertIsNone(launch()["spotify"])
            profile = Path(tmp)/"alpaca-sonora/profile"
            profile.parent.mkdir()
            profile.write_text("spotify-sonora\n")
            self.assertEqual(launch()["spotify"], "sonora")
            self.assertIsNone(launch("--desktop")["spotify"])
            self.assertIsNone(launch("--local", tmp)["spotify"])


class Artwork(unittest.TestCase):
    def test_async_cover_is_lossless_and_cancellation_drops_stale_results(self):
        from gi.repository import Gio, GLib, Soup
        url = "https://i.scdn.co/image/unit"
        png = (ROOT / "desktop/alpacasonora.png").read_bytes()
        for cancelled in (True, False):
            with tempfile.TemporaryDirectory() as tmp, patch.object(Soup.Message, "new") as message:
                player = Mock(cache=Path(tmp), meta={}, cover=url)
                message.return_value.get_status.return_value = 200
                headers = message.return_value.get_response_headers.return_value
                headers.get_content_length.return_value = len(png)
                stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(png))
                player.session.send_finish.return_value = stream
                catalog.fetch_cover(player, url)
                callback = player.session.send_async.call_args.args[-1]
                import weakref
                readers = []

                class Reader(catalog.CoverRead):
                    def __init__(self, *args):
                        super().__init__(*args)
                        readers.append(weakref.ref(self))

                with patch.object(catalog, "CoverRead", Reader):
                    callback(player.session, None)
                if cancelled:
                    player.request.cancel()
                ctx = GLib.MainContext.default()
                import time
                end = time.monotonic()+2
                while not stream.is_closed() and time.monotonic() < end:
                    ctx.iteration(False)
                    time.sleep(.001)
                self.assertTrue(stream.is_closed())
                self.assertIsNone(readers[0]())
                if cancelled:
                    self.assertFalse(player.meta)
                    self.assertEqual(list(Path(tmp).iterdir()), [])
                else:
                    self.assertEqual(player.art.read_bytes(), png)
                    self.assertEqual(player.meta["mpris:artUrl"], player.art.as_uri())
