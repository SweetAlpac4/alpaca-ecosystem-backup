"""MPRIS playback modes without acquiring a name on the desktop bus."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/sonora/config"))
try:
    from gi.repository import Gio, GLib
    import sonora_mpris as mpris
except ImportError:
    raise unittest.SkipTest("Gio unavailable")


class PlaybackModes(unittest.TestCase):
    def setUp(self):
        self.controls = mpris.Controls.__new__(mpris.Controls)
        self.controls.player = Mock()
        self.controls.bus = Mock()
        self.controls.last = {}
        self.state = dict(Metadata={}, PlaybackStatus="Paused", Position=17,
                          Shuffle=False, LoopStatus="None")
        self.controls.player.snapshot.return_value = self.state

    def write(self, key, signature, value):
        return self.controls.set(None, None, mpris.PATH, mpris.PLAYER, key,
                                 GLib.Variant(signature, value))

    def test_writable_properties_use_absolute_commands(self):
        props = mpris.interface(mpris.PLAYER).properties
        writable = {p.name: p.signature for p in props if p.flags & Gio.DBusPropertyInfoFlags.WRITABLE}
        self.assertEqual(writable, {"Shuffle": "b", "LoopStatus": "s"})
        for key, value, command in (("Shuffle", True, "ShuffleOn"), ("Shuffle", False, "ShuffleOff"),
                                    ("LoopStatus", "Playlist", "RepeatAll"),
                                    ("LoopStatus", "Track", "RepeatOne"),
                                    ("LoopStatus", "None", "RepeatOff")):
            with self.subTest(key=key, value=value):
                self.assertTrue(self.write(key, writable[key], value))
                self.controls.player.control.assert_called_with(command)
                self.state[key] = value
                result = self.controls.get(None, None, mpris.PATH, mpris.PLAYER, key)
                self.assertEqual((result.get_type_string(), result.unpack()), (writable[key], value))

    def test_rejected_requests_do_not_publish_confirmations(self):
        self.assertFalse(self.write("LoopStatus", "s", "Album"))
        self.assertFalse(self.write("Shuffle", "i", 1))
        self.assertFalse(self.write("PlaybackStatus", "s", "Playing"))
        self.controls.player.control.assert_not_called()
        self.controls.player.control.side_effect = RuntimeError("inactive")
        self.assertFalse(self.write("Shuffle", "b", True))
        self.controls.bus.emit_signal.assert_not_called()

    def test_changes_follow_snapshot_and_ignore_position(self):
        self.controls.update(dict(self.state))
        emit = self.controls.bus.emit_signal
        emit.reset_mock()
        self.controls.update(dict(self.state, Position=22))
        emit.assert_not_called()
        state = dict(self.state, Shuffle=True, LoopStatus="Track")
        self.controls.update(state)
        self.controls.update(state)
        emit.assert_called_once()
        self.assertEqual(emit.call_args.args[-1].unpack(),
                         (mpris.PLAYER, {"Shuffle": True, "LoopStatus": "Track"}, []))
        self.controls.player.snapshot.assert_not_called()


if __name__ == "__main__":
    unittest.main()
