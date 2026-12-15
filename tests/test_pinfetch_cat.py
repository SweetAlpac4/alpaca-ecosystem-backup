"""Checks for the animated Ghostty header, without a running terminal."""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/pinfetch/runtime"))
from pinfetch import calico, panel


class CatTests(unittest.TestCase):
    def setUp(self):
        self.cat = calico.Calico()
        self.lines = [""] * 7 + ["", "─" * 116, ""]
        self.cat.fit(39, 158, self.lines, 0)

    def test_walk_turn_return_and_nap(self):
        cat = self.cat
        self.assertEqual(cat.frame(0), (144, 6, 0))
        for state in ("walk", "pause", "walk", "nap"):
            start = cat.until
            cat.frame(start)
            self.assertEqual(cat.state, state)
            for i in range(40):
                now = start + (cat.until - start) * i / 40
                x, y, pose = cat.frame(now)
                self.assertTrue(39 <= x <= 144 and 0 <= y <= 6)
                self.assertTrue(cat.tiles[pose])
        self.assertEqual(cat.x, 144)

    def test_mouse_hits_only_cat_and_handles_partial_click(self):
        cat = self.cat
        shown = cat.frame(0)
        cat.mouse(b"\x1b[<0;50;8M\x1b[<0;147;9m\x1b[<64;147;9M", shown, 0.1)
        self.assertEqual(cat.state, "nap")
        cat.mouse(b"\x1b[<0;14", shown, 0.2)
        cat.mouse(b"7;9M", shown, 0.3)
        self.assertEqual(cat.state, "aside")
        self.assertTrue(105 * 0.085 <= cat.duration <= 105 * 0.12)
        first_step = cat.duration / 105
        self.assertEqual(cat.frame(0.3 + 4 * first_step)[:2], (140, 5))
        self.assertEqual(cat.frame(0.3 + 8 * first_step)[:2], (136, 6))
        self.assertEqual(cat.frame(cat.until)[:2], (39, 6))
        with patch.object(calico.random, "choice", return_value=6):
            self.assertEqual(cat.frame(cat.until)[:2], (39, 6))

    def test_each_pose_uses_its_own_image_and_local_coordinates(self):
        cat = self.cat
        self.assertEqual(len(set(cat.image_ids)), 12)
        for frame, image_id in enumerate(cat.image_ids):
            self.assertIn(f",i={image_id};", cat.upload)
            color = ";".join(map(str, image_id.to_bytes(3, "big")))
            self.assertIn(f"\x1b[38;2;{color}m", cat.paint(0, 0, frame))
            for x, y, tile in cat.tiles[frame]:
                self.assertEqual(tile, "\U0010eeee" + calico.MARKS[y] + calico.MARKS[x])

    def test_no_long_naps_on_dates_or_calendar(self):
        cat = self.cat
        self.lines[-2] = " " * 105 + "16 Dec 2026"
        cat.fit(39, 158, self.lines, 1)
        self.assertIsNone(cat.frame(1))
        self.assertIsNotNone(cat.frame(4))
        cat.fit(2, 53, [""] * 4, 5)
        self.assertEqual(cat.frame(5), (39, 0, 0))

    def test_walk_restores_cached_rows_without_rerunning_content(self):
        size = os.terminal_size((159, 10))
        with (patch.object(panel.ghostty, "in_session", return_value=True),
              patch.object(panel.config, "load", return_value={"cat": "yes"}),
              patch.object(panel.Panel, "fit_height", return_value=size),
              patch.object(panel.os, "get_terminal_size", return_value=size),
              patch.object(panel.layout, "render", return_value=self.lines[:9]) as render,
              patch.object(panel, "_write") as write):
            header = panel.Panel()
            header.image_id = 123
            header.draw()
            header.animate(header.cat.until + 1)
            self.assertTrue(write.call_args.args[0].startswith("".join(header.text[-4:])))
            self.assertEqual(len(header.text), 10)
            render.assert_called_once()
