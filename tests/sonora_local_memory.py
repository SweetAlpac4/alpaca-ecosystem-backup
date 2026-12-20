"""Isolate the GStreamer Player from the daemon, TUI, WebSocket and FFT."""
from ctypes import CDLL
import gc
import json
from pathlib import Path
import sys
import time
import tracemalloc

from gi.repository import GLib

sys.path.insert(0, str(Path.home() / ".config/pinfetch"))
from sonora_local import Player


def main(folder, seconds):
    loop = GLib.MainLoop()
    start = time.monotonic()
    counter = 0
    malloc_trim = CDLL("libc.so.6").malloc_trim

    def sample(stage):
        keys = {"Rss", "Pss", "Pss_Anon", "Pss_File", "Pss_Shmem",
                "SwapPss", "Private_Clean", "Private_Dirty"}
        sample = {}
        for line in Path("/proc/self/smaps_rollup").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in keys:
                sample[key] = int(value.split()[0])
        current, peak = tracemalloc.get_traced_memory()
        print(json.dumps(dict(stage=stage, elapsed_s=round(time.monotonic() - start, 1),
                              switches=counter, python_bytes=current, python_peak_bytes=peak,
                              fds=len(list(Path("/proc/self/fd").iterdir())), **sample)), flush=True)
        return True

    def switch():
        nonlocal counter
        player.control("Next" if counter % 2 == 0 else "Previous")
        counter += 1
        return True

    tracemalloc.start(1)
    player = Player(folder, False, lambda: None, lambda message: print(message, file=sys.stderr))
    player.control("Play")
    GLib.timeout_add_seconds(1, lambda: sample("initial") and False)
    sampling = GLib.timeout_add_seconds(30, sample, "running")
    switching = GLib.timeout_add_seconds(5, switch)
    GLib.timeout_add_seconds(seconds, loop.quit)
    try:
        loop.run()
        sample("before_gc")
        gc.collect()
        sample("after_gc")
        malloc_trim(0)
        sample("after_trim")
    finally:
        GLib.source_remove(sampling)
        GLib.source_remove(switching)
        player.close()
    del player
    gc.collect()
    malloc_trim(0)
    sample("after_player_close")


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]))
