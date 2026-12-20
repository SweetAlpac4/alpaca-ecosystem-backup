"""Local queue traversal without opening a GStreamer sink or a user session."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/sonora/config"))


class LocalPlaybackModes(unittest.TestCase):
    def setUp(self):
        try:
            from sonora_local import Library, Player
        except ImportError as exc:
            if exc.name != "gi":
                raise
            self.skipTest("Gio unavailable")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for track in ("a", "b", "c", "outside"):
            (self.root / f"{track}.wav").touch()
        self.mix = self.root / "mix.m3u"
        self.mix.write_text("c.wav\na.wav\nb.wav\n")
        self.duplicate = self.root / "duplicate.m3u8"
        self.duplicate.write_text("a.wav\nb.wav\nb.wav\n")
        self.player = player = Player.__new__(Player)
        self.library = player.library = Library(self.root)
        player.changed, player.notice = Mock(), Mock()
        player.gst = Mock()
        player.pipeline = Mock()
        player.pipeline.query_position.return_value = True, 20_000_000
        player.pipeline.query_duration.return_value = True, 60_000_000_000
        player.session = None
        player.serial = 0
        player.play(self.mix.as_uri())

    def end(self):
        self.player.message(None, SimpleNamespace(type=self.player.gst.MessageType.EOS))

    def titles(self):
        return [item.title for item in self.library.choices("song", "")]

    def test_default_finishes_in_playlist_order(self):
        self.assertEqual(self.titles(), ["a", "b"])
        self.end()
        self.end()
        self.assertEqual(self.player.meta["xesam:title"], "b")
        self.end()
        self.assertEqual(self.player.status, "Stopped")

    def test_modes_change_while_paused_without_touching_the_pipeline(self):
        player = self.player
        player.control("Pause")
        player.pipeline.reset_mock()
        player.control("Shuffle")
        for loop in ("Playlist", "Track", "None"):
            player.control("Repeat")
            self.assertEqual(self.library.loop, loop)
        player.control("RepeatOne")
        self.assertEqual(player.pipeline.mock_calls, [])
        state = player.snapshot()
        self.assertEqual((state["Shuffle"], state["LoopStatus"]), (True, "Track"))
        self.assertEqual((state["PlaybackStatus"], state["Position"]), ("Paused", 20_000))
        player.control("Sequential")
        state = player.snapshot()
        self.assertEqual((state["Shuffle"], state["LoopStatus"]), (False, "None"))

    def test_shuffle_and_previous_follow_the_same_playlist_rows(self):
        player = self.player
        player.control("Next")
        with patch("random.shuffle", side_effect=list.reverse) as shuffle:
            player.control("ShuffleOn")
            player.control("ShuffleOn")
            shuffle.assert_called_once()
        self.assertEqual(player.meta["xesam:title"], "a")
        self.assertEqual(self.titles(), ["b", "c"])
        self.end()
        self.assertEqual(player.meta["xesam:title"], "b")
        player.control("Previous")
        self.assertEqual(player.meta["xesam:title"], "a")
        player.control("Next")
        self.end()
        self.assertEqual(player.meta["xesam:title"], "c")
        self.assertFalse(self.titles())
        self.end()
        self.assertEqual(player.status, "Stopped")
        player.control("ShuffleOff")
        self.assertEqual(self.titles(), ["a", "b"])

    def test_repeat_one_only_intercepts_natural_end(self):
        player = self.player
        player.control("RepeatOne")
        first = player.serial
        self.end()
        self.assertGreater(player.serial, first)
        self.assertEqual(player.meta["xesam:title"], "c")
        player.control("Next")
        self.end()
        self.assertEqual(player.meta["xesam:title"], "a")
        player.control("Previous")
        self.assertEqual(player.meta["xesam:title"], "c")
        player.control("RepeatOff")
        self.end()
        self.assertEqual(player.meta["xesam:title"], "a")

    def test_explicit_playlist_starts_and_repeat_all_wrap(self):
        player = self.player
        player.control("RepeatOne")
        with patch("random.shuffle", side_effect=list.reverse):
            player.play(self.mix.as_uri(), "ShuffleOn")
        self.assertEqual((player.meta["xesam:title"], self.library.loop), ("b", "None"))
        player.control("RepeatAll")
        player.control("Previous")
        self.assertEqual(player.meta["xesam:title"], "c")
        self.assertEqual(self.titles(), ["b", "a"])
        self.end()
        self.assertEqual(player.meta["xesam:title"], "b")
        player.play(self.mix.as_uri(), "Sequential")
        self.assertEqual((player.meta["xesam:title"], self.library.loop), ("c", "None"))
        self.assertEqual(self.titles(), ["a", "b"])
        self.assertFalse(player.snapshot()["Shuffle"])

    def test_duplicate_row_survives_shuffle_selection_and_session_restore(self):
        from sonora_session import Session
        with patch("random.shuffle", side_effect=list.reverse):
            self.player.play(self.duplicate.as_uri())
            self.player.control("Shuffle")
        earlier, later = self.library.choices("song", "")
        self.assertNotEqual(earlier.link, later.link)
        self.player.play(later.link)
        self.assertEqual(self.library.index, 1)
        self.assertFalse(self.titles())
        with patch.dict("os.environ", XDG_DATA_HOME=str(self.root)):
            session = Session(self.root)
            session.save(self.library, 20_000_000)
            restored = type(self.library)(self.root)
            self.assertEqual(session.restore(restored), 20_000_000)
        self.assertEqual((restored.playlist, restored.index), (self.duplicate.as_uri(), 1))
        self.player.control("Sequential")
        self.assertEqual(self.titles(), ["b"])
        self.player.play((self.root / "a.wav").as_uri())
        self.assertEqual(self.library.playlist, self.duplicate.as_uri())
        self.assertEqual(self.titles(), ["b", "b"])

    def test_invalid_playlist_and_stale_row_leave_playback_untouched(self):
        self.player.control("RepeatOne")
        self.duplicate.write_text("../outside.wav\n")
        with self.assertRaises(RuntimeError):
            self.player.play(self.duplicate.as_uri(), "ShuffleOn")
        self.duplicate.write_text("outside.wav\n")
        (self.root / "outside.wav").unlink()
        with self.assertRaises(RuntimeError):
            self.player.play(self.duplicate.as_uri(), "Sequential")
        with self.assertRaises(RuntimeError):
            self.player.play((self.root / "a.wav").as_uri() + "#2")
        self.assertEqual(self.titles(), ["a", "b"])
        self.assertEqual(self.library.loop, "Track")
        self.assertEqual(self.player.status, "Playing")
        self.assertEqual(self.player.serial, 1)
