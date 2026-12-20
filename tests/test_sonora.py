"""Sonora tests use no Spotify account, display server or audio device."""
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/sonora/config"))
import sonora_nap
from sonora_wave import Wave


class Pixels:
    def __init__(self):
        self.cells = {}

    def addch(self, y, x, char, color):
        if char == " ":
            self.cells.pop((x, y), None)
        else:
            self.cells[x, y] = (char, color)


class SonoraTests(unittest.TestCase):
    def test_auto_performance_reads_battery_once(self):
        import tempfile
        from sonora_ipc import PERFORMANCE, performance_profile
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", SONORA_PERFORMANCE="auto"):
            supply = Path(tmp) / "BAT0"
            supply.mkdir()
            (supply / "type").write_text("Battery")
            state = supply / "status"
            state.write_text("Discharging")
            self.assertEqual(performance_profile(supply.parent), PERFORMANCE["eco"])
            state.write_text("Charging")
            self.assertEqual(performance_profile(supply.parent), PERFORMANCE["balanced"])

    def test_pixel_equivalence(self):
        cat = sonora_nap.Tabby()
        cat.style = lambda a, b: (a, b)
        for width, rows in [(41, 18), (30, 13), (18, 8)]:
            screen = Pixels()
            last = None
            for tick in range(120):
                pixels = sonora_nap.scene(width, rows, tick)
                reference = Pixels()
                cat.draw_pixels(reference, 1, 2, pixels)
                cat.draw_pixels(screen, 1, 2, pixels, last)
                self.assertEqual(screen.cells, reference.cells)
                last = pixels

    def test_stereo_power_and_band_lifetime(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy unavailable")
        with self.subTest("anti-phase"):
            wave = Wave()
            self.addCleanup(wave.close)
            pcm = np.arange(2048, dtype=np.int16) * 10
            wave._pending = bytearray(np.stack([pcm, -pcm], axis=1).tobytes())
            levels = wave._spectrum({14, 26}, 1)
            expected = np.fft.rfft(np.stack([pcm, -pcm], axis=1) * wave._window, axis=0)
            np.testing.assert_array_equal(wave._cumulative, np.cumsum(np.sum(np.abs(expected)**2, axis=1)))
            self.assertGreater(max(levels[14]), 0)
            wave._spectrum({26}, 2)
            self.assertEqual(list(wave._bands), [26])

    def test_native_band_smoothing_matches_numpy(self):
        from sonora_wave import NativeWave
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy unavailable")
        wave = Wave()
        self.addCleanup(wave.close)
        native = NativeWave("unused")
        pcm = np.rint(8192 * np.sin(np.arange(2048) * .17)).astype("<i2")
        for now, gain in ((1, 1), (1.05, 2), (1.1, 0), (1.2, 1)):
            wave._pending = bytearray(np.stack([gain * pcm, -gain * pcm], axis=1).tobytes())
            legacy = wave._spectrum({14, 26}, now)
            for width, levels in legacy.items():
                np.testing.assert_allclose(native.levels(width, wave._cumulative, min(.2, now-native.stamp)),
                                           levels, atol=1e-10)
            native.stamp = now

    def test_stream_switch_reaps_reader_and_discards_old_pcm(self):
        wave = Wave()
        self.addCleanup(wave.close)
        reader = wave._reader = Mock()
        wave._pending.extend(b"old")
        wave._bands[14] = object()
        with patch("sonora_wave.time.monotonic", return_value=2):
            wave.stream_changed()
        reader.kill.assert_called_once()
        reader.stdout.close.assert_called_once()
        reader.wait.assert_called_once()
        self.assertFalse(wave._pending)
        self.assertFalse(wave._bands)
        self.assertEqual(wave._retry_at, 2.1)

    def test_listening_totals_only_count_one_start_across_pause(self):
        import tempfile
        from sonora_stats import Listening, totals
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", XDG_DATA_HOME=tmp):
            listen = Listening()
            listen.update("local", "/track/a", True, 1)
            listen.update("local", "/track/a", False, 4)
            listen.update("local", "/track/a", True, 25)
            listen.update("local", "/track/b", True, 27)
            listen.update("local", None, False, 28)
            result, = totals()
            self.assertEqual((result["source"], result["seconds"], result["starts"]), ("local", 6, 2))

    def test_selected_link_reaches_player(self):
        try:
            import sonora_daemon as daemon
        except ImportError:
            self.skipTest("Gio unavailable")
        controller = Mock(backend=None)
        client = Mock()
        item = dict(title="Song", link="spotify:track:example", subtitle="Artist")
        daemon.Daemon.command(controller, client, "play", 1, item)
        self.assertEqual(controller.submit.call_args.args[-1].link, item["link"])


class LocalFiles(unittest.TestCase):
    def setUp(self):
        import tempfile
        try:
            import sonora_local
        except ImportError:
            self.skipTest("Gio unavailable")
        self.local = sonora_local
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.first = self.root / "first song.wav"
        self.second = self.root / "other.flac"
        for track in (self.first, self.second):
            track.touch()

    def test_library_limits_playlist_to_regular_files_in_folder(self):
        playlist = self.root / "test.m3u"
        playlist.write_text("#EXTM3U\nother.flac\n../outside.mp3\nlink.wav\nhttps://test.invalid/file.wav\nfirst song.wav\n")
        (self.root / "link.wav").symlink_to(self.first)
        library = self.local.Library(self.root)
        self.assertEqual(library.choices("song", "FIRST")[0].link, self.first.as_uri())
        self.assertEqual(library.choices("playlist", "")[0].title, "test")
        library.select(playlist.as_uri())
        self.assertEqual(library.queue, [self.second, self.first])
        self.assertEqual(library.choices("song", "")[0].link, self.first.as_uri())
        with self.assertRaises(RuntimeError):
            library.select("file:///outside.wav")

    def test_recursive_library_is_opt_in_and_playlists_use_their_folder(self):
        nested = self.root / "artist" / "album"
        nested.mkdir(parents=True)
        song = nested / "third.opus"
        song.touch()
        playlist = nested / "mix.m3u"
        playlist.write_text("third.opus\n../../other.flac\n../../../outside.mp3\n")
        (self.root / "alias").symlink_to(nested, target_is_directory=True)
        self.assertEqual(self.local.Library(self.root).choices("song", "third"), [])
        library = self.local.Library(self.root, recursive=True)
        self.assertEqual([row.link for row in library.choices("song", "third")], [song.as_uri()])
        library.select(playlist.as_uri())
        self.assertEqual(library.queue, [song, self.second])

    def test_fuzzy_local_search_preserves_exact_priority_and_cancels(self):
        from threading import Event
        another = self.root / "firts song.wav"
        another.touch()
        library = self.local.Library(self.root, fuzzy=True)
        self.assertEqual([hit.link for hit in library.choices("song", "first")], [self.first.as_uri()])
        self.assertEqual(library.choices("song", "fisrt song")[0].link, self.first.as_uri())
        self.assertEqual(self.local.Library(self.root).choices("song", "fisrt song"), [])
        stop = Event()
        stop.set()
        self.assertEqual(library.choices("song", "fisrt song", stop), [])

    def test_local_session_restores_the_exact_playlist_row(self):
        from sonora_session import Session
        with patch.dict("os.environ", XDG_DATA_HOME=str(self.root)):
            data = self.root / "repeat.m3u"
            data.write_text("other.flac\nfirst song.wav\nother.flac\n")
            library = self.local.Library(self.root)
            library.select(data.as_uri())
            library.index = 2
            session = Session(library.root)
            session.save(library, 12_000_000_000)
            restored = self.local.Library(self.root)
            self.assertEqual(session.restore(restored), 12_000_000_000)
            self.assertEqual(restored.queue, library.queue)
            self.assertEqual(restored.index, 2)
            data.unlink()
            restored = self.local.Library(self.root)
            self.assertEqual(session.restore(restored), 12_000_000_000)
            self.assertEqual(restored.queue[restored.index], self.second)

    def test_finished_local_queue_clears_saved_position(self):
        from types import SimpleNamespace
        player = self.local.Player.__new__(self.local.Player)
        player.gst = SimpleNamespace(MessageType=SimpleNamespace(ERROR=0, EOS=1))
        player.library = self.local.Library(self.root)
        player.library.index = len(player.library.queue) - 1
        player.stop, player.checkpoint, player.changed = Mock(), Mock(), Mock()
        player.message(None, SimpleNamespace(type=1))
        player.stop.assert_called_once()
        player.checkpoint.assert_called_once_with(0)
        player.changed.assert_called_once()

    def test_synced_lyrics_and_cover(self):
        lrc = self.first.with_suffix(".lrc")
        lrc.write_text("[ti:Title]\n[00:04.50][00:01.02]one\n[00:02.009]two")
        result = self.local.lyrics(self.first.as_uri())
        self.assertEqual([row["start_ms"] for row in result["lines"]], [1020, 2009, 4500])
        lrc.write_text("[00:00]" * 1000 + "x" * 1000)
        with self.assertRaises(RuntimeError):
            self.local.lyrics(self.first.as_uri())
        cover = self.root / "cover.png"
        cover.touch()
        self.assertEqual(self.local.sidecar(self.first, ["cover.jpg", "cover.png"]), cover)

    def test_idle_shutdown_only_retains_opted_in_active_playback(self):
        from sonora_daemon import Daemon
        daemon = Mock(backend=Mock(keep=True, status="Playing"), shutdown_timer=0)
        with patch("sonora_daemon.GLib.timeout_add") as schedule:
            Daemon.idle_shutdown(daemon)
            schedule.assert_not_called()
            daemon.backend.status = "Paused"
            Daemon.idle_shutdown(daemon)
            schedule.assert_called_once_with(1200, daemon.loop.quit)


class RenderFrames(unittest.TestCase):
    def test_lyrics_change_without_a_full_repaint(self):
        import curses
        from types import SimpleNamespace
        from bench_panels import Screen
        import sonora_ui
        with patch.multiple(curses, create=True, has_colors=lambda: False), \
                patch.dict("os.environ", SONORA_REDUCED_MOTION="1"):
            live = sonora_ui.View(Screen())
            ref = sonora_ui.View(Screen())
            app = SimpleNamespace(online=True, mode=None, jobs={}, status_note="",
                                  wave_view=False, status="Playing", notice="", line_index=0,
                                  lyric_note="Memuat lirik", starts=[0, 3500, 7200],
                                  lines=["first lyrics", "new line with a longer title", "third line"],
                                  meta={"xesam:title": "Song", "mpris:length": 10_000_000})
            for position in (0, 3_499_999, 3_500_000, 7_200_000, 1_000_000):
                app.position = position
                live.draw(app, position / 1_000_000)
                ref.layout_key = None
                ref.draw(app, position / 1_000_000)
                self.assertEqual(live.screen.cells, ref.screen.cells)


    def test_intermediate_frames_match_full_curses_repaint(self):
        import curses
        from types import SimpleNamespace
        from bench_panels import Screen
        import sonora_ui
        with patch.multiple(curses, create=True, has_colors=lambda: True, COLORS=256,
                            COLOR_PAIRS=256, init_pair=lambda *_: None, use_default_colors=lambda: None,
                            color_pair=lambda i: i), patch("time.monotonic", side_effect=lambda: tick/20):
            tick = 0
            for h, w in ((28, 47), (21, 35), (36, 75)):
                live = sonora_ui.View(Screen())
                ref = sonora_ui.View(Screen())
                for view in (live, ref):
                    view.screen.getmaxyx = lambda: (h, w)
                for tick in range(100):
                    levels = [] if tick in (0, 23, 24) else [((i+tick) % 12)/12 for i in range(30)]
                    app = SimpleNamespace(online=True, mode=None, jobs={}, status_note="", wave_view=True, levels=levels,
                                          sample=lambda n: levels[:n], status="Playing", position=tick*50000,
                                          notice="Notice" if tick == 54 else "",
                                          meta={"xesam:title": "One" if tick < 51 else "Two",
                                                "xesam:artist": ["Radiohead"], "mpris:length": 6000000})
                    live.draw(app)
                    ref.layout_key = None
                    ref.draw(app)
                    self.assertEqual(live.screen.cells, ref.screen.cells)
                    self.assertEqual(live.hits, ref.hits)
