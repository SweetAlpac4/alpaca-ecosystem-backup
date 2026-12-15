#!/usr/bin/env python3
"""Restore the native Codex patch kit without activating it."""

import argparse
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = (
    "README.md",
    "launch",
    "rollback",
    "assets/mascot.rs",
    "assets/mayrell.tmTheme",
    "assets/tui.toml",
    "assets/mayrell/pet.json",
    "assets/mayrell/spritesheet.webp",
    "patches/0.177.4.patch",
    "patches/CODEX-LICENSE",
    "patches/CODEX-NOTICE",
    "scripts/assets.py",
    "scripts/build.sh",
    "scripts/manage.py",
    "scripts/prepare.sh",
    "scripts/smoke.py",
    "scripts/stage.sh",
    "tests/assets.sha256",
)


def restore(home):
    destination = home / ".local/share/codex-mayrell"
    backup = None
    for name in FILES:
        target = destination / name
        if target.resolve() != target or target.is_symlink():
            raise ValueError(f"Tujuan memakai symlink: {target}")
        if not (ROOT / name).is_file():
            raise ValueError(f"Kit Mayrell belum lengkap. Berkas {name} tidak ditemukan.")
    for name in FILES:
        source = ROOT / name
        target = destination / name
        executable = name in ("launch", "rollback") or name.endswith(".sh")
        if target.exists():
            if target.read_bytes() == source.read_bytes() and (
                not executable or os.access(target, os.X_OK)
            ):
                continue
            if backup is None:
                state = home / ".local/state/backup"
                if not state.resolve().is_relative_to(home):
                    raise ValueError("Direktori cadangan di luar home")
                state.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix="before-restore-mayrell-", dir=state))
                print(f"Salinan kit Mayrell lama di {backup}")
            saved = backup / target.relative_to(home)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            staged = Path(tmp) / target.name
            shutil.copyfile(source, staged)
            staged.chmod(0o755 if executable else 0o644)
            staged.replace(target)
    print(f"Kit Mayrell Codex dipulihkan ke {destination}. Baca README.md di sana untuk aktivasi.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument(
        "--install-deps",
        action="store_true",
        help="Diterima untuk kompatibilitas dengan restore.py",
    )
    args = parser.parse_args()
    try:
        restore(args.home.expanduser().resolve())
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan kit Mayrell gagal: {exc}") from exc
