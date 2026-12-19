"""Measure extended cell storage after 5,000 animation steps in private tmux."""
import curses
import os
from pathlib import Path
import random
import runpy
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch


def sample(step, output):
    if step % 1000:
        return
    row = subprocess.check_output(
        ["tmux", "display-message", "-p", "-t", os.environ["TMUX_PANE"], "#{history_all_bytes}"],
        text=True,
    )
    fields = row.strip().split(",")
    if len(fields) != 6:
        raise RuntimeError("Expected tmux 3.6 history_all_bytes")
    print(step, fields[-1], file=output, flush=True)


def animate(module, output):
    home = Path.home()
    sys.path[:0] = [str(home / ".config/pinfetch"), str(home / ".local/share/kitty-pinfetch")]
    if module == "pinfetch":
        from pinfetch import panel
        random.seed(12)
        header = panel.Panel()
        header.cfg["image"] = ""
        header.in_ghostty = True
        header.image_id = 13
        header.fit_height = lambda h: os.get_terminal_size()
        header.content = lambda: ["", "x"*80, "─"*110, "測試 • hello", "", "clock 12:12",
                                  "", "", "─"*110]
        panel._quiet_terminal()
        header.draw()
        start = header.cat.start
        for i in range(5001):
            header.animate(start + .11*i)
            sample(i, output)
    else:
        ui = runpy.run_path(str(home / ".local/bin/spotify-panel"), run_name="bench")

        def draw(screen):
            app = ui["Panel"](screen)
            with patch.object(time, "monotonic", lambda: i/5):
                for i in range(5001):
                    app.view.draw(app)
                    sample(i, output)

        curses.wrapper(draw)


def measure(home, module, width, height):
    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, HOME=str(home), SHELL="/bin/sh", TERM="xterm-256color")
        for key in ("TMUX", "TMUX_PANE", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
            env.pop(key, None)
        output = Path(directory) / "samples"
        tmux = ["tmux", "-S", directory + "/server", "-f", "/dev/null"]
        try:
            subprocess.run([*tmux, "new-session", "-d", "-x", str(width), "-y", str(height),
                            sys.executable, str(Path(__file__).resolve()), "--worker", module,
                            str(output)], env=env, check=True)
            for _ in range(300):
                if output.exists() and len(output.read_text().splitlines()) == 6:
                    print(module, "step extended_bytes")
                    print(output.read_text(), end="")
                    return
                time.sleep(.1)
            raise RuntimeError(f"{module} timed out, check tmux and the restored tree")
        finally:
            subprocess.run([*tmux, "kill-server"], stderr=subprocess.DEVNULL, env=env)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        with open(sys.argv[3], "x") as output:
            animate(sys.argv[2], output)
    elif len(sys.argv) == 2:
        root = Path(sys.argv[1]).resolve()
        measure(root, "pinfetch", 159, 10)
        measure(root, "sonora", 47, 28)
    else:
        raise SystemExit("usage: python3 tests/bench_tmux_grid.py RESTORED_HOME")
