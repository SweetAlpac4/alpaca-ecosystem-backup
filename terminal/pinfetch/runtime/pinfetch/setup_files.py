"""Add and remove pinfetch lines in kitty.conf and the shell rc files.

Every change is wrapped in marker lines, so it can be found and removed later:
    # >>> kitty-pinfetch >>>
    ...
    # <<< kitty-pinfetch <<<
A backup is made the first time a file is changed (file.pinfetch-backup).
"""

import os
import re
import shutil
from pathlib import Path

from pinfetch import paths

START = "# >>> kitty-pinfetch >>>"
END = "# <<< kitty-pinfetch <<<"
BLOCK = re.compile(r"\n?" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)


def _backup(path):
    backup = path.with_name(path.name + ".pinfetch-backup")
    if path.exists() and not backup.exists():
        shutil.copy2(path, backup)
    return backup


def has_block(path):
    try:
        return START in path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False


def set_block(path, body):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    _backup(path)
    text = BLOCK.sub("\n", text).rstrip("\n")
    block = f"{START}\n{body.rstrip()}\n{END}\n"
    path.write_text((text + "\n\n" if text else "") + block, encoding="utf-8")


def remove_block(path):
    path = Path(path)
    if not has_block(path):
        return False
    text = BLOCK.sub("\n", path.read_text(encoding="utf-8"))
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    return True


# --- kitty.conf -------------------------------------------------------------

def socket_path():
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return f"unix:{base}/kitty-pinfetch-{{kitty_pid}}"


def kitty_block(remote):
    if remote:
        return (
            "# Remote control lets pinfetch open, size and close the panel.\n"
            "# socket-only: only programs of your own user account can use it.\n"
            "allow_remote_control socket-only\n"
            f"listen_on {socket_path()}\n"
        )
    return (
        "# Open the panel when kitty starts (remote control is off).\n"
        f"startup_session {paths.SESSION_FILE}\n"
    )


def session_text():
    return (
        "# Made by kitty-pinfetch. Used when remote control is off.\n"
        "layout splits\n"
        f"launch --title pinfetch --var pinfetch=header --allow-remote-control {paths.LAUNCHER} panel\n"
        "launch --location=hsplit --bias=75\n"
        "focus\n"
    )


def conflicts_in_kitty_conf():
    """Settings outside our block that may fight with ours."""
    try:
        text = BLOCK.sub("\n", paths.KITTY_CONF.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    found = []
    for line in text.splitlines():
        key = line.strip().split(" ", 1)[0]
        if key in ("allow_remote_control", "listen_on", "startup_session", "enabled_layouts"):
            found.append(line.strip())
    return found


def write_kitty(remote):
    paths.SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.SESSION_FILE.write_text(session_text(), encoding="utf-8")
    set_block(paths.KITTY_CONF, kitty_block(remote))


def remote_is_on():
    try:
        text = paths.KITTY_CONF.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    match = BLOCK.search(text)
    return bool(match and "allow_remote_control" in match.group(0))


# --- shell rc files ------------------------------------------------------------

def shell_line(shell):
    init = paths.SHELL_DIR / f"init.{shell}"
    return f'[ -f "{init}" ] && . "{init}"'


def write_shell(shell):
    paths.SHELL_DIR.mkdir(parents=True, exist_ok=True)
    src = paths.PACKAGE_DIR / "shell" / f"init.{shell}"
    text = src.read_text(encoding="utf-8").replace("@PINFETCH@", str(paths.LAUNCHER))
    (paths.SHELL_DIR / f"init.{shell}").write_text(text, encoding="utf-8")
    set_block(paths.RC_FILES[shell], shell_line(shell))


# --- program files -----------------------------------------------------------

LAUNCHER_TEXT = """#!/usr/bin/env python3
# kitty-pinfetch launcher (made by the installer)
import sys
sys.path.insert(0, {data!r})
if sys.argv[1:] == ["panel"]:
    from pinfetch.panel import run
    sys.exit(run())
from pinfetch.cli import main
sys.exit(main())
"""


def copy_program():
    target = paths.DATA_DIR / "pinfetch"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(paths.PACKAGE_DIR, target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    assets = paths.DATA_DIR / "assets"
    if paths.SAMPLE_IMAGE.exists():
        assets.mkdir(parents=True, exist_ok=True)
        shutil.copy2(paths.SAMPLE_IMAGE, assets / paths.SAMPLE_IMAGE.name)

    paths.BIN_DIR.mkdir(parents=True, exist_ok=True)
    paths.LAUNCHER.write_text(LAUNCHER_TEXT.format(data=str(paths.DATA_DIR)), encoding="utf-8")
    paths.LAUNCHER.chmod(0o755)


def remove_program():
    if paths.DATA_DIR.exists():
        shutil.rmtree(paths.DATA_DIR)
    if paths.LAUNCHER.exists():
        paths.LAUNCHER.unlink()
