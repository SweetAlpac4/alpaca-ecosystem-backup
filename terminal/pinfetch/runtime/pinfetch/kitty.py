"""Talk to kitty with its remote control (`kitten @ ...`)."""

import json
import os
import subprocess

from pinfetch.image import kitten_cmd

HEADER_VAR = "pinfetch=header"


def window_id():
    try:
        return int(os.environ.get("KITTY_WINDOW_ID", ""))
    except ValueError:
        return None


def socket_available():
    """True when this shell can use remote control (pinfetch remote on, kitty restarted)."""
    return bool(os.environ.get("KITTY_LISTEN_ON"))


def rc(*args, timeout=3):
    cmd = kitten_cmd()
    if not cmd:
        return None
    try:
        return subprocess.run(cmd + ["@", *args], capture_output=True, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return None


def ls():
    result = rc("ls")
    if not result or result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except ValueError:
        return None


def tab_of(data, wid):
    for os_window in data or []:
        for tab in os_window.get("tabs", []):
            if any(w.get("id") == wid for w in tab.get("windows", [])):
                return tab
    return None


def is_header(win):
    return (win.get("user_vars") or {}).get("pinfetch") == "header"


def header_in(tab):
    return next((w for w in tab.get("windows", []) if is_header(w)), None)


def others_in(tab, wid):
    return [w for w in tab.get("windows", []) if w.get("id") != wid and not is_header(w)]
