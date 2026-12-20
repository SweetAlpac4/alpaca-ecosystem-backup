"""Playback order shared by local audio, Soloist, the panel and remote clients."""
from pathlib import Path
import curses
import runpy
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "terminal/sonora"
sys.path.insert(0, str(ROOT / "config"))
from sonora_ipc import MODE_ACTIONS, playback_modes


class Modes(unittest.TestCase):
    def test_repeat_cycle_preserves_shuffle(self):
        state = True, "None"
        for loop in ("Playlist", "Track", "None"):
            state = playback_modes("Repeat", *state)
            self.assertEqual(state, (True, loop))
        self.assertEqual(playback_modes("Shuffle", False, "Track"), (True, "Track"))

    def test_absolute_commands_are_idempotent(self):
        expected = {"Sequential": (False, "None"), "ShuffleOn": (True, "Track"),
                    "ShuffleOff": (False, "Track"), "RepeatOff": (True, "None"),
                    "RepeatOne": (True, "Track"), "RepeatAll": (True, "Playlist")}
        self.assertEqual(MODE_ACTIONS, set(expected) | {"Repeat", "Shuffle"})
        for command, state in expected.items():
            with self.subTest(command=command):
                self.assertEqual(playback_modes(command, True, "Track"), state)
                self.assertEqual(playback_modes(command, *state), state)


class DaemonModes(unittest.TestCase):
    def setUp(self):
        try:
            from sonora_daemon import Daemon
        except ImportError as exc:
            self.skipTest(str(exc))
        self.daemon = d = Daemon.__new__(Daemon)
        d.backend = Mock(spotify=False)
        d.changed = Mock()
        d.bus = Mock()
        self.client = Mock()

    def test_remote_and_picker_route_only_known_actions(self):
        d = self.daemon
        d.remote(self.client, "repeat-one")
        d.backend.control.assert_called_once_with("RepeatOne")
        d.command(self.client, "control", "Sequential")
        d.backend.control.assert_called_with("Sequential")
        choice = dict(title="Test", subtitle="", link="file:///mix.m3u")
        for action in ("Shuffle", "RepeatOne", "unknown"):
            d.command(self.client, "play", 1, choice, action)
            d.backend.play.assert_not_called()
        d.command(self.client, "play", 1, choice, "ShuffleOn")
        d.backend.play.assert_called_once_with(choice["link"], "ShuffleOn")

    def test_desktop_modes_use_properties_and_require_support(self):
        d = self.daemon
        d.backend = None
        d.modes = ("modes", "desktop", True, "Track")
        with patch("sonora.call") as send:
            d.playback_control("Sequential")
            self.assertEqual([c.args[3].unpack()[1:] for c in send.call_args_list],
                             [("Shuffle", False), ("LoopStatus", "None")])
            d.modes = ("modes", "desktop", None, None)
            with self.assertRaises(RuntimeError):
                d.playback_control("Repeat")
            self.assertEqual(send.call_count, 2)

    def test_paused_mode_event_does_not_resend_metadata(self):
        d = self.daemon
        d.bus.is_closed.return_value = False
        d.controls = Mock(bus=d.bus)
        d.clients = {self.client}
        d.listening = d.snapshot = d.track = d.modes = None
        d.start_wave = d.cancel_lyrics = d.sync_lyrics = Mock()
        d.backend.snapshot.return_value = dict(PlaybackStatus="Paused", Position=0,
                                               Metadata={}, Shuffle=False, LoopStatus="None")
        with patch("sonora.get_status", return_value=(None, "")):
            d.refresh()
            self.client.send.reset_mock()
            d.backend.snapshot.return_value["Shuffle"] = True
            d.refresh()
            d.refresh()
            self.client.send.assert_called_once_with("modes", "local", True, "None")


class PanelModes(unittest.TestCase):
    def setUp(self):
        from bench_panels import Screen
        with patch.object(sys, "path", sys.path.copy()), patch.dict("os.environ", HOME=str(ROOT)), \
                patch.object(curses, "has_colors", return_value=False):
            panel = runpy.run_path(str(ROOT / "bin/spotify-panel"))["Panel"]
            p = self.panel = panel(Screen())
            p.view.tabby.animate = False
            p.send = Mock()
            p.receive("status", True, "", "Paused", 0, {"xesam:title": "Test"}, 0.)
            p.receive("modes", "spotify", False, "None")
            p.view.draw(p, 0.)
        self.playlists = [dict(title=f"Mix {i}", subtitle="Playlist",
                               link="spotify:playlist:" + str(i).zfill(22)) for i in range(36)]

    def show_list(self):
        p = self.panel
        p.handle("p")
        p.receive("choices", p.sequence, "", self.playlists)
        p.view.draw(p, 0.)

    @patch.object(curses, "has_colors", lambda: False)
    def test_clickable_modes_and_incremental_render_at_each_width(self):
        p, view = self.panel, self.panel.view
        for height, cols in ((28, 47), (21, 35), (15, 30), (11, 18)):
            view.screen.getmaxyx = lambda: (height, cols)
            view.draw(p, 0.)
            for loop in ("Playlist", "Track", "None"):
                with self.subTest(height=height, cols=cols, loop=loop):
                    p.receive("modes", "spotify", not p.shuffle, loop)
                    with patch.object(view.screen, "erase", side_effect=AssertionError):
                        view.draw(p, 0.)
                    frame, hits = view.screen.cells, view.hits.copy()
                    view.layout_key = None
                    view.draw(p, 0.)
                    self.assertEqual(view.screen.cells, frame)
                    self.assertEqual(view.hits, hits)
                    buttons = {k: (a, b) for row, a, b, k in hits if row == view.mode_row}
                    self.assertEqual(set(buttons), set("S01R" if view.width >= 28 else "SR"))
                    for a, b in buttons.values():
                        self.assertTrue(view.left <= a < b <= view.right)
                    with patch.object(curses, "getmouse", return_value=(
                            0, buttons["S"][1] - 1, view.mode_row, 0, curses.BUTTON1_PRESSED)):
                        p.handle(p.mouse())
                        p.send.assert_called_with("control", "Shuffle")

    def test_local_keys_and_disconnect(self):
        p = self.panel
        p.receive("modes", "local", True, "Track")
        for key, action in (("1", "RepeatOff"), ("0", "Sequential"), ("R", "Repeat"), ("S", "Shuffle")):
            p.handle(key)
            p.send.assert_called_with("control", action)
        p.receive("modes", "local", False, "None")
        p.handle("1")
        p.send.assert_called_with("control", "RepeatOne")
        p.handle("p")
        item = dict(title="Mix", subtitle="", link="file:///mix.m3u")
        p.receive("choices", p.sequence, "", [item])
        p.handle("S")
        p.send.assert_called_with("play", p.sequence, item, "ShuffleOn")
        p.disconnect()
        self.assertIsNone(p.shuffle)
        self.assertIsNone(p.loop)
        self.assertFalse(p.items)

    def test_playlist_detail_keeps_parent_target_and_esc_restores_cursor(self):
        p = self.panel
        self.show_list()
        p.handle("last")
        self.assertEqual(p.index, 35)
        p.handle("page_up")
        self.assertEqual(p.index, 35 - p.view.page_size())
        p.handle("first")
        p.handle("page_down")
        row = p.index
        p.handle("i")
        track = dict(title="Song", subtitle="Artist", link="spotify:track:" + "x"*22)
        p.receive("choices", p.sequence, "", [track])
        p.view.draw(p, 0.)
        self.assertIn("S", {h[3] for h in p.view.hits})
        p.handle("escape")
        self.assertEqual((p.mode, p.index), ("playlist", row))
        p.send.assert_called_with("cancel")
        p.handle("i")
        p.receive("choices", p.sequence, "", [track])
        p.handle("S")
        p.send.assert_called_with("play", p.sequence, self.playlists[row], "ShuffleOn")
        p.receive("play", p.sequence, "", None)
        self.assertIsNone(p.parent_list)
        self.assertIsNone(p.detail)
        self.assertFalse(p.items)

    def test_typing_does_not_play_or_toggle_modes(self):
        p = self.panel
        self.show_list()
        p.handle("/")
        p.send.reset_mock()
        for letter in "SR10":
            p.handle(letter)
        self.assertEqual(p.query, "SR10")
        p.send.assert_not_called()
        p.handle("enter")
        p.send.assert_called_once_with("choices", p.sequence, "playlist", "SR10")
        p.receive("choices", p.sequence, "", self.playlists)
        p.handle("0")
        p.send.assert_called_with("play", p.sequence, self.playlists[0], "Sequential")
