#!/usr/bin/python3
"""Pulihkan tema Ghostty Rose Pine Moon untuk ZapFast."""
import argparse
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
THEME = "Ghostty Rose Pine Moon.json"
WALLPAPER = "kucing-kota-moon.png"


def read_settings(path):
    if not path.exists():
        return {}
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"Format pengaturan tidak dikenal: {path}")
    return value


def xdg_home(variable, home, fallback):
    value = Path(os.environ.get(variable) or "")
    return value if home == Path.home().resolve() and value.is_absolute() else home / fallback


def restore(home):
    config = xdg_home("XDG_CONFIG_HOME", home, ".config") / "zapfast"
    state = xdg_home("XDG_STATE_HOME", home, ".local/state") / "zapfast"
    wallpaper = config / "wallpapers" / WALLPAPER
    settings = config / "settings.json"
    accounts = config / "accounts.json"
    backup_dir = home / ".local/state/backup"
    for path in (config, state, settings, accounts, backup_dir):
        if path.resolve() != path or not path.is_relative_to(home):
            raise ValueError(f"Tujuan memakai symlink atau berada di luar home: {path}")

    files = {
        config / "themes" / THEME: ((ROOT / THEME).read_bytes(), 0o644),
        wallpaper: ((ROOT / WALLPAPER).read_bytes(), 0o644),
    }
    preferences = read_settings(settings)
    if preferences.get("custom_theme") != THEME:
        preferences["custom_theme"] = THEME
        preferences.pop("custom_theme_cache", None)
        files[settings] = (encode_settings(preferences), 0o600)

    active = read_settings(accounts).get("active")
    if isinstance(active, str) and re.fullmatch(r"[1-9][0-9]*", active):
        account_settings = state / "accounts" / active / "settings.json"
        if account_settings.resolve() != account_settings:
            raise ValueError(f"Pengaturan akun memakai symlink: {account_settings}")
        if account_settings.is_file():
            preferences = read_settings(account_settings)
            if preferences.get("wallpaper_image") != str(wallpaper):
                preferences["wallpaper_image"] = str(wallpaper)
                files[account_settings] = (encode_settings(preferences), 0o600)

    for path in files:
        if path.resolve() != path or path.is_symlink():
            raise ValueError(f"Tujuan memakai symlink: {path}")
    backup = None
    for path, (contents, mode) in files.items():
        if path.is_file() and path.read_bytes() == contents:
            continue
        if path.exists():
            if backup is None:
                backup_dir.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix="before-restore-zapfast-", dir=backup_dir))
                print(f"Salinan pengaturan lama di {backup}")
            saved = backup / path.relative_to(home)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, saved)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as staging:
            staged = Path(staging) / path.name
            staged.write_bytes(contents)
            staged.chmod(mode)
            staged.replace(path)
    print(f"Tema ZapFast siap. Pilih {wallpaper} di pengaturan wallpaper jika diperlukan.")


def encode_settings(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--install-deps", action="store_true", help="Tema bisa dipulihkan luring")
    args = parser.parse_args()
    try:
        restore(args.home.expanduser().resolve())
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan ZapFast gagal: {exc}") from exc
