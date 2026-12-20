"""Rendering, cache and child ownership tests without a live desktop."""
import base64
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/pinfetch/runtime"))
from pinfetch import children, gif_cache, image, layout, panel


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_cache_round_trip_and_invalidation(self):
        source = self.root / "input.gif"
        source.write_bytes(b"source")
        command = [sys.executable, "--image-id=123", str(source)]
        frames = [b"rgb", b"rgba", b"rgba"]
        payload = gif_cache.color(123)
        for i, data in enumerate(frames):
            tmp = self.root / str(i)
            tmp.write_bytes(data)
            payload += (b"\033_Ga=f,t=t,s=1,v=1,S=%d,i=123,z=50;" % len(data)
                        + base64.b64encode(os.fsencode(tmp)).rstrip(b"=") + b"\033\\")
        with patch.dict(os.environ, XDG_CACHE_HOME=str(self.root)), \
                patch.object(gif_cache, "TEMP", re.compile(rb".+")), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                    command, 0, payload)) as run:
            cold = gif_cache.replay(command, source, 123)
            warm = gif_cache.replay([command[0], "--image-id=456", command[-1]], source, 456)
            run.assert_called_once()
            self.assertEqual(warm, gif_cache.retag(cold, 123, 456))
            self.assertIn(gif_cache.color(456), warm)
            self.assertEqual(warm.count(b",i=456,z=50"), 3)
            packed = next(self.root.rglob("*.frames")).read_bytes()
            self.assertEqual(packed[:-len(cold)-8], b"rgbrgba")
            self.assertEqual(re.findall(rb"O=(\d+)", warm), [b"0", b"3", b"3"])
            self.assertFalse(any((self.root / str(i)).exists() for i in range(3)))
            old = gif_cache.key_for(source, command)
            source.write_bytes(b"update")
            self.assertNotEqual(old, gif_cache.key_for(source, command))

    def test_cache_bounds_and_active_transfer_grace(self):
        item = self.root / ("0" * 64 + ".frames")
        item.write_bytes(b"123456")
        with patch.object(gif_cache, "LIMIT", 10):
            self.assertFalse(gif_cache.reserve(self.root, 5))
            os.utime(item, (0, 0))
            self.assertTrue(gif_cache.reserve(self.root, 5))
            self.assertFalse(item.exists())

    def test_import_preserves_original_bytes(self):
        src = Path(__file__).resolve().parents[1] / "terminal/pinfetch/config/images/ayame.gif"
        with patch.object(image.paths, "IMAGES_DIR", self.root), patch.object(image, "BIG_FILE", 1):
            copied, _ = image.add(src)
            self.assertEqual(copied.read_bytes(), src.read_bytes())

    def test_tmux_rows_overwrite_without_erasing_image_or_extended_offsets(self):
        row, = panel._text_rows(["a好"], 3, 10, overwrite=True)
        self.assertTrue(row.endswith(layout.RESET + " " * 4))
        self.assertNotIn("\x1b[K", row)
        self.assertEqual(panel._text_rows(["abc"], 3)[0][-3:], "\x1b[K")

    def test_unchanged_rows_are_not_repainted(self):
        header = panel.Panel()
        header.in_ghostty = True
        header.text = ["first", "last"]
        with patch.object(panel, "_write") as write:
            header.animate(0, True, header.text)
            write.assert_not_called()
            header.animate(1, True, ["old", "last"])
            write.assert_called_once_with("first")
        self.assertEqual(layout.cut("a好bcd", 4), "a好…")

    def test_shell_timeout_stops_child(self):
        pidfile = self.root / "child.pid"
        with self.assertRaises(subprocess.TimeoutExpired):
            children.capture(f"sleep 30 & echo $! > {pidfile}; wait", shell=True, timeout=.2)
        path = Path("/proc") / pidfile.read_text().strip() / "stat"
        for _ in range(100):
            try:
                if path.read_text().split()[2] == "Z":
                    break
            # procfs can report ESRCH when the task exits after open()
            # succeeds but before read() obtains its stat data.
            except (FileNotFoundError, ProcessLookupError):
                break
            time.sleep(.01)
        else:
            self.fail("command outlived the panel")
