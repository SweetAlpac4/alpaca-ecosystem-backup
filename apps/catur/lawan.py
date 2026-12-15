"""Offline engine picker and shortcut to Chess TUI's Play Bot setup."""
import curses
import os
from pathlib import Path
import random
import signal
import sys
import tomllib

BOTS = {
    "toga": "Toga II 3",
    "ethereal": "Ethereal 12",
    "glaurung": "Glaurung 2.2",
    "stockfish": "Stockfish 17.1",
}
OPTIONS = {**BOTS, "acak": "Acak"}


def previous():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        with (config / "chess-tui/config.toml").open("rb") as f:
            return Path(tomllib.load(f).get("engine_path", "")).name
    except (OSError, ValueError):
        return ""


def choose(screen, active):
    keys = list(OPTIONS)
    idx = keys.index(active) if active in keys else 0
    curses.curs_set(0)
    curses.set_escdelay(40)
    title = curses.A_BOLD
    selected = curses.A_REVERSE
    if curses.has_colors() and curses.COLORS >= 256:
        curses.use_default_colors()
        curses.init_pair(1, 117, -1)
        curses.init_pair(2, 17, 117)
        title |= curses.color_pair(1)
        selected = curses.color_pair(2) | curses.A_BOLD
    while True:
        h, w = screen.getmaxyx()
        width = min(54, w - 2)
        y, x = max(0, (h-13)//2), max(0, (w-width)//2)
        screen.erase()

        def line(i, label, attr=0):
            if y+i < h and width > 0:
                screen.addnstr(y+i, x, label, width, attr)

        if h < 10 or w < 25:
            line(0, "Perbesar panel · q keluar")
        else:
            line(0, "  ♞   Lawan bot", title)
            for pos, (key, label) in enumerate(OPTIONS.items()):
                prefix = "›" if idx == pos else " "
                num = "A" if key == "acak" else str(pos + 1)
                if width >= 44:
                    hint = {"toga": "paling ringan", "stockfish": "RAM lebih besar",
                            "acak": "ganti lawan"}.get(key, "")
                    label = f"{label:16}{hint}"
                hint = " • aktif" if key == active else ""
                line(2+pos, f" {prefix}  {num}   {label}{hint}".ljust(width),
                     selected if pos == idx else 0)
            line(8, "  ↑ ↓ pilih   Enter lanjut   q keluar")
            line(10, "  Di layar berikutnya, ubah nilai dengan ← →.")
            line(11, "  Tekan Enter untuk lanjut sampai partai dimulai.")
        c = screen.getch()
        if c in (27, ord("q")):
            return None
        if c in (curses.KEY_UP, ord("k")):
            idx = (idx-1) % len(keys)
        if c in (curses.KEY_DOWN, ord("j")):
            idx = (idx+1) % len(keys)
        if c in (10, 13, curses.KEY_ENTER):
            return keys[idx]
        if c in (ord("a"), ord("A")):
            return "acak"
        if ord("1") <= c < ord("1")+len(BOTS):
            return keys[c-ord("1")]


def play(app, args):
    if len(args) > 1 or (args and args[0].lower() not in (*OPTIONS, "--help", "-h", "--list")):
        sys.exit("Pilih " + ", ".join(OPTIONS) + " atau jalankan 'catur bot'.")
    if args in (["--help"], ["-h"], ["--list"]) or not (sys.stdin.isatty() and sys.stdout.isatty()):
        for key, name in OPTIONS.items():
            print(f"catur bot {key:12}  {name}")
        print("Atur waktu, warna, kedalaman, dan kesulitan dengan ← → lalu Enter.")
        return
    current = previous()
    name = args[0].lower() if args else curses.wrapper(choose, current)
    if not name:
        return
    if name == "acak":
        name = random.choice([key for key in BOTS if key != current])
    engine = app.parent / "bot" / name
    if any(c.isspace() for c in str(engine)):
        engine = engine.relative_to(app.parent)
    if not os.access(engine, os.X_OK):
        sys.exit(f"Engine {name} belum tersedia.")
    setup = app.parent / "bot-setup"
    if os.access(setup, os.X_OK):
        os.execv(setup, [str(setup), str(app), str(engine)])
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    os.execv(app, [str(app), "--engine-path", str(engine)])
