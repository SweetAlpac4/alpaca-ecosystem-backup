"""Bounded truecolor clear/redraw workload for isolated tmux/Ghostty runs."""
import os
import sys
import time

ready, seconds = sys.argv[1], float(sys.argv[2])
with open(ready, "w") as f:
    f.write(f"{os.getpid()} {time.monotonic()}")
end = time.monotonic() + seconds
i = 0
while time.monotonic() < end:
    # Exercise RGB clear-to-end-of-line plus emoji/combining and animation text.
    r, g, b = i % 256, (i * 7) % 256, (i * 13) % 256
    sys.stdout.write(f"\x1b[1;1H\x1b[48;2;{r};{g};{b}m\x1b[K\x1b[38;2;240;144;92m🐈\u0301 frame {i:08d} 界\x1b[0m")
    sys.stdout.flush()
    i += 1
    time.sleep(0.1)
sys.stdout.write("\x1b[0m\x1b[2J\x1b[H")
sys.stdout.flush()
