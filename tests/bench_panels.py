"""Repeatable CPU microbenchmarks. Run against a disposable restore.py --home tree.

No desktop, provider, artwork fetch or audio output is used. The screen records
terminal cells, so these timings include drawing but exclude terminal transport.
"""
import curses
import os
from pathlib import Path
from statistics import median
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch


class Screen:
    def __init__(self):
        self.erase()

    def getmaxyx(self):
        return 28, 47

    def erase(self):
        self.cells = {}

    def clearok(self, value):
        pass

    def addstr(self, row, col, text, style=0):
        for offset, char in enumerate(text):
            cell = row, col + offset
            if char == " " and not style:
                self.cells.pop(cell, None)
            else:
                self.cells[cell] = char, style

    def addch(self, row, col, char, style):
        self.cells[row, col] = char, style

    def refresh(self):
        pass


def measure(name, call, count):
    samples = []
    for _ in range(3):
        start = time.process_time_ns()
        for i in range(count):
            call(i)
        samples.append((time.process_time_ns() - start) / count / 1000)
    print(f"{name:16} {median(samples):9.2f} {max(samples):9.2f}", flush=True)


def main(home):
    os.environ["HOME"] = str(home)
    sys.path[:0] = [str(home / ".config/pinfetch"), str(home / ".local/share/kitty-pinfetch")]
    from pinfetch import calico, layout
    import sonora_ui as ui
    from sonora_wave import Wave

    app = SimpleNamespace(online=False, meta={}, notice="", mode=None, jobs={}, status="",
                          status_note=ui.NOT_RUNNING, starts=[0, 2000, 4000],
                          lines=["test line one", "line two", "line three"],
                          line_index=0, wave_view=False, sample=lambda count: [.35] * count)
    print("CPU µs/call         median      peak")
    tick = 0
    with patch.multiple(curses, create=True, has_colors=lambda: True, COLORS=256,
                        COLOR_PAIRS=256, init_pair=lambda *_: None,
                        use_default_colors=lambda: None, color_pair=lambda n: n), \
            patch.object(time, "monotonic", lambda: tick / 5):
        view = ui.View(Screen())

        def draw(i):
            nonlocal tick
            tick = i
            app.position = i * 200000
            view.draw(app)

        measure("Offline", draw, 400)
        app.online = True
        app.status = "Playing"
        app.meta = {"xesam:title": "Synthetic playback fixture", "xesam:artist": ["Radiohead"],
                    "mpris:length": 180000000, "mpris:artUrl": "file:///nonexistent-artwork"}
        measure("Lyrics", draw, 400)
        app.wave_view = True
        measure("Spectrum UI", draw, 400)

    wave = Wave()
    try:
        wave._pending = bytearray(range(256)) * 32
        wave._spectrum({14, 26}, 1)
        stamp = 2

        def spectrum(_):
            nonlocal stamp
            stamp += .05
            wave._spectrum({14, 26}, stamp)

        measure("Stereo FFT", spectrum, 1200)
    finally:
        wave.close()
    measure("Cut Unicode", lambda _: layout.cut("abc 常" * 40, 110), 400)
    measure("12 poses", lambda _: calico.Calico(), 12)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 tests/bench_panels.py RESTORED_HOME")
    main(Path(sys.argv[1]).resolve())
