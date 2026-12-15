#!/usr/bin/python3
"""Exercise bot turns from both sides, using SGR mouse and keyboard input.

Run with python3 turn_test.py [/path/to/chess-tui]
A local mock UCI engine waits until the test explicitly allows it to move.
All configuration, save files, and test signals stay inside a temporary HOME.
"""

import json
import os
from pathlib import Path
import sys
import tempfile
import time

import pexpect

DEFAULT = Path.home() / ".local/share/catur/chess-tui"
BINARY = Path(sys.argv[1]).absolute() if len(sys.argv) > 1 else DEFAULT
STUB = '''#!/usr/bin/python3
from pathlib import Path
import sys
import time

home = Path.home()
for line in sys.stdin:
    msg = line.strip()
    if msg == "uci":
        print("id name DelayedTest\\nuciok", flush=True)
    elif msg == "isready":
        print("readyok", flush=True)
    elif msg.startswith("position fen "):
        side = msg.split()[3]
    elif msg.startswith("go "):
        (home / "thinking").touch()
        deadline = time.monotonic() + 10
        while not (home / "release").exists():
            if time.monotonic() >= deadline:
                sys.exit("Timed out waiting for test to release engine")
            time.sleep(.02)
        print("bestmove " + ("d7d5" if side == "b" else "e2e4"), flush=True)
    elif msg == "quit":
        break
'''


def drain(p, duration=.10):
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        try:
            p.read_nonblocking(65536, timeout=.025)
        except pexpect.TIMEOUT:
            pass


def wait_for(p, predicate, description):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        drain(p, .04)
        if predicate():
            return
    raise AssertionError("Timeout waiting for " + description)


def click(x, y):
    # Crossterm SGR coordinates in a 111-column, 30-row terminal.
    return f"\033[<0;{x};{y}M\033[<0;{x};{y}m"


def test(black, mouse):
    with tempfile.TemporaryDirectory(prefix="catur-turn-") as temp:
        home = Path(temp)
        cfg = home / ".config/chess-tui"
        cfg.mkdir(parents=True)
        stub = home / "slow"
        stub.write_text(STUB)
        stub.chmod(0o700)
        (cfg / "config.toml").write_text(
            f'engine_path = "{stub}"\n'
            "sound_enabled = false\nanimations_enabled = false\n"
            "kitty_graphics_enabled = false\n"
        )
        env = dict(os.environ, HOME=temp, XDG_CONFIG_HOME=str(home / ".config"),
                   XDG_CACHE_HOME=str(home / ".cache"), XDG_DATA_HOME=str(home / ".local/share"),
                   TERM="tmux-256color", TERM_PROGRAM="tmux", COLORTERM="truecolor")
        env.pop("TMUX", None)
        env.pop("CHESS_TUI_RESUME_DIR", None)
        env.pop("TMUX_PANE", None)
        p = pexpect.spawn(str(BINARY), ["--no-sound"], env=env, cwd=temp, dimensions=(30, 111),
                          timeout=4, encoding="utf-8")
        p.delaybeforesend = .015

        def moves():
            try:
                return json.loads((cfg / "resume_bot.json").read_text())["moves_uci"]
            except (FileNotFoundError, ValueError):
                return []

        try:
            p.expect("Play Game")
            p.send("\r")
            p.expect("Play Bot")
            p.send("jj\r")
            drain(p)
            p.send("\r" + ("l" if black else "") + "\r\r\r")
            p.expect("History")
            drain(p)

            before = [] if black else ["e2e4"]
            if not black:
                p.send(click(51, 23) + click(51, 17))  # e2-e4
            wait_for(p, lambda: (home / "thinking").is_file(), "mock engine search")
            assert moves() == before, ("unexpected starting moves", moves())

            # e7-e5 with White at bottom, d2-d4 with Black at bottom.
            p.send(click(51, 8) + click(51, 14) if mouse else "kkk\rjj\r")
            drain(p, .35)
            assert moves() == before, ("played the engine's move", moves())

            (home / "release").touch()
            wait_for(p, lambda: len(moves()) > len(before), "bot move")
            bot = before + (["e2e4"] if black else ["d7d5"])
            assert moves() == bot, ("wrong engine reply", moves())

            # Confirm the player can still move after control returns.
            (home / "release").unlink()
            if black:
                p.send(click(51, 23) + click(51, 17))  # d7-d5
            else:
                p.send(click(67, 26) + click(59, 20))  # g1-f3
            wait_for(p, lambda: len(moves()) > len(bot), "human move after bot")
            expected = bot + (["d7d5"] if black else ["g1f3"])
            assert moves() == expected, ("invalid next turn", moves())
            return expected
        finally:
            if p.isalive():
                p.send("q")
                try:
                    p.expect(pexpect.EOF, timeout=.45)
                except pexpect.TIMEOUT:
                    pass
            (home / "release").touch()
            p.close(force=True)
            time.sleep(.05)


if __name__ == "__main__":
    failures = 0
    for black in (False, True):
        for mouse in (True, False):
            label = f'{"black" if black else "white"} {"mouse" if mouse else "keyboard"}'
            try:
                result = test(black, mouse)
            except AssertionError as error:
                failures += 1
                print("FAIL", label, error, flush=True)
            else:
                print("PASS", label, result, flush=True)
    sys.exit(int(failures > 0))
