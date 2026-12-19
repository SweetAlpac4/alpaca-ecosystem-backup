"""Manage the panel in a dedicated tmux session inside Ghostty."""

import os
import subprocess
import time
from contextlib import contextmanager
from shlex import quote

from pinfetch.paths import CONFIG_DIR

# Expands to the marked pane's ID, or an empty string if the panel is hidden.
PANEL_ID = "#{P:#{?@pinfetch_panel,#{pane_id},}}"


def detected():
    return (in_session() or os.environ.get("TERM_PROGRAM") == "ghostty"
            or os.environ.get("TERM") == "xterm-ghostty")


def in_session():
    return bool(os.environ.get("PINFETCH_GHOSTTY") == "1" and pane())


def pane():
    return os.environ.get("TMUX_PANE")


def _split(launcher):
    return [
        "split-window", "-vbf", "-l", "25%", "--", str(launcher), "panel",
        ";", "set-option", "-p", "@pinfetch_panel", "1",
        ";", "last-pane",
    ]


def start(launcher, auto_start):
    import uuid
    cmd = ["tmux", "-L", f"pinfetch-{uuid.uuid4().hex}", "-f", os.devnull]
    shell = os.environ.get("SHELL", "")
    if os.path.basename(shell) == "bash" and os.path.isabs(shell) and os.access(shell, os.X_OK):
        # The outer shell already ran its login setup. Load .bashrc in each tmux pane.
        cmd.extend(["start-server", ";", "set-option", "-g", "default-command", f"exec {quote(shell)} -i", ";"])
    cmd.extend([
        "new-session", "-e", "PINFETCH_GHOSTTY=1",
        # Each invocation owns a private server. Close every window on PTY
        # hangup, including when the client dies without running a shell trap.
        ";", "set-option", "-s", "exit-unattached", "on",
        ";", "set-option", "status", "off",
    ])
    if auto_start:
        cmd.extend([";", *_split(launcher)])
    cmd.extend([";", "source-file", "-q", str(CONFIG_DIR / "ghostty.tmux.conf")])
    os.execvp(cmd[0], cmd)


def _tmux(*args):
    try:
        return subprocess.run(["tmux", *args], capture_output=True, text=True,
                              timeout=3, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def toggle(launcher):
    panel = _tmux("display-message", "-p", "-t", pane(), PANEL_ID)
    if panel is None:
        return False
    if panel:
        return _tmux("kill-pane", "-t", panel) is not None
    return show(launcher)


def show(launcher):
    # Keep the existence check and split together so simultaneous calls cannot
    # create two panels. select-pane also handles calls from inactive panes.
    split = ["select-pane", "-t", pane(), ";", *_split(launcher)]
    return _tmux("if-shell", "-F", "-t", pane(), PANEL_ID, "", _command(split)) is not None


def _command(args):
    # tmux accepts a command list as the branch of if-shell.
    return " ".join(arg if arg == ";" else quote(arg) for arg in args)


def fit_height(rows):
    size = os.get_terminal_size()
    total = _tmux("display-message", "-p", "-t", pane(), "#{window_height}")
    if total and total.isdigit():
        height = min(rows, max(1, int(total) - 3))
        if size.lines != height and _tmux("resize-pane", "-t", pane(), "-y", str(height)) is not None:
            # tmux updates the pane's PTY after the resize command returns.
            deadline = time.monotonic() + 0.35
            while time.monotonic() < deadline:
                size = os.get_terminal_size()
                if size.lines == height:
                    break
                time.sleep(0.01)
    return size


def enable_images():
    return _tmux("set-option", "-p", "-t", pane(), "allow-passthrough", "on") is not None


@contextmanager
def preview_images():
    # Preserve the shell pane's option and its inheritance after the preview.
    previous = _tmux("show-options", "-pqv", "-t", pane(), "allow-passthrough")
    if previous is None or previous in ("on", "all"):
        yield previous is not None
        return
    enabled = enable_images()
    try:
        yield enabled
    finally:
        if enabled:
            if previous:
                _tmux("set-option", "-p", "-t", pane(), "allow-passthrough", previous)
            else:
                _tmux("set-option", "-pu", "-t", pane(), "allow-passthrough")


def alone():
    panes = _tmux("list-panes", "-t", pane(), "-F", "#{pane_id}")
    return panes == pane()
