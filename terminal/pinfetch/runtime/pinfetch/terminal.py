"""Identify the emulator for display, including the active tmux client."""

import os
import re
from pathlib import Path

from pinfetch import ghostty


ALPACA = "Alpaca Terminal"
NAMES = {
    "alpaca-terminal": ALPACA,
    "ghostty": "Ghostty",
    "kitty": "Kitty",
    "wezterm": "WezTerm",
    "wezterm-gui": "WezTerm",
    "alacritty": "Alacritty",
    "foot": "foot",
    "footclient": "foot",
    "gnome-terminal": "GNOME Terminal",
    "gnome-terminal-server": "GNOME Terminal",
    "kgx": "GNOME Console",
    "konsole": "Konsole",
    "xterm": "XTerm",
}
TERM_NAMES = {
    "xterm-ghostty": "Ghostty",
    "xterm-kitty": "Kitty",
    "alacritty": "Alacritty",
    "alacritty-direct": "Alacritty",
    "foot": "foot",
    "foot-direct": "foot",
    "wezterm": "WezTerm",
}
VERSION = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


def _process_terminal(pid):
    for _ in range(32):
        if pid <= 1:
            break
        proc = Path("/proc") / str(pid)
        try:
            exe = Path(os.readlink(proc / "exe")).name.removesuffix(" (deleted)")
            if name := NAMES.get(exe.lower()):
                return name
        except OSError:
            pass
        try:
            stat = (proc / "stat").read_text(errors="replace")
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            break
    return ""


def _tmux_client(pane):
    # list-clients scopes the lookup to the pane's session. display-message
    # can pick a client from another session when this one is detached.
    rows = ghostty._tmux("list-clients", "-t", pane, "-F",
                         "#{client_activity}|#{client_pid}|#{client_termname}|#{client_termtype}")
    newest = None
    for row in (rows or "").splitlines():
        try:
            activity, pid, term, version = row.split("|", 3)
            client = int(activity), int(pid), term, version
        except ValueError:
            continue
        if newest is None or client[0] > newest[0]:
            newest = client
    return newest


def display_name():
    program = os.environ.get("TERM_PROGRAM", "").strip()
    program_name = NAMES.get(program.lower(), program)
    if program.lower() in ("tmux", "screen"):
        program_name = ""
    term_name = TERM_NAMES.get(os.environ.get("TERM", ""), "")
    alpaca = VERSION.fullmatch(os.environ.get("ALPACA_TERMINAL_VERSION", ""))

    pane = ghostty.pane()
    if os.environ.get("TMUX") and pane:
        client = _tmux_client(pane)
        if client:
            _, pid, term, version = client
            if name := _process_terminal(pid):
                return name
            kind = re.split(r"[\s(/]", version.lower(), maxsplit=1)[0]
            if name := NAMES.get(kind) or TERM_NAMES.get(term, ""):
                # tmux can recognize the Ghostty protocol even when the
                # attached emulator's process is outside this namespace.
                return ALPACA if name == "Ghostty" and alpaca else name
    elif name := _process_terminal(os.getpid()):
        return name

    # Ghostty's compatibility metadata is shared by both applications.
    # Prefer Alpaca's version marker unless current evidence identifies
    # a different emulator.
    if term_name and term_name != "Ghostty":
        return term_name
    if program_name and program_name != "Ghostty":
        return program_name
    if alpaca:
        return ALPACA
    if program_name or term_name or ghostty.in_session():
        return program_name or term_name or "Ghostty"
    if os.environ.get("KITTY_WINDOW_ID"):
        return "Kitty"
    return ""
