"""Playback order shared by local audio, Soloist, the panel and remote clients."""
from pathlib import Path
import sys
import unittest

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
