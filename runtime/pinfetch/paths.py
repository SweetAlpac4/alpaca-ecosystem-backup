"""All file locations used by pinfetch, in one place."""

import os
from pathlib import Path

HOME = Path.home()


def _xdg(name, default):
    value = os.environ.get(name)
    return Path(value) if value else HOME / default


CONFIG_DIR = _xdg("XDG_CONFIG_HOME", ".config") / "pinfetch"
CONFIG_FILE = CONFIG_DIR / "config"
IMAGES_DIR = CONFIG_DIR / "images"
SHELL_DIR = CONFIG_DIR / "shell"
SESSION_FILE = CONFIG_DIR / "kitty-session.conf"
BOXES_FILE = CONFIG_DIR / "boxes.conf"

DATA_DIR = _xdg("XDG_DATA_HOME", ".local/share") / "kitty-pinfetch"
BIN_DIR = HOME / ".local" / "bin"
LAUNCHER = BIN_DIR / "pinfetch"

KITTY_CONF = _xdg("XDG_CONFIG_HOME", ".config") / "kitty" / "kitty.conf"

RC_FILES = {
    "zsh": Path(os.environ.get("ZDOTDIR", HOME)) / ".zshrc",
    "bash": HOME / ".bashrc",
}


def runtime_dir():
    """A private folder for small state files (process ids)."""
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    path = Path(base) / f"pinfetch-{os.getuid()}"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent
SAMPLE_IMAGE = REPO_DIR / "assets" / "sample.gif"
