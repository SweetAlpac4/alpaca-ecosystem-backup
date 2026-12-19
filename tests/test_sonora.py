"""Sonora tests use no Spotify account, display server or audio device."""
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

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

    def test_selected_link_reaches_player(self):
        try:
            import sonora_daemon as daemon
        except ImportError:
            self.skipTest("Gio unavailable")
        controller = Mock(local=None)
        client = Mock()
        item = dict(title="Song", link="spotify:track:example", subtitle="Artist")
        daemon.Daemon.command(controller, client, "play", 1, item)
        self.assertEqual(controller.submit.call_args.args[-1].link, item["link"])
