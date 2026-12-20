"""Playback order shared by local audio, Soloist, the panel and remote clients."""
from pathlib import Path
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
