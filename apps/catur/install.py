#!/usr/bin/env python3
"""Pasang Chess TUI dan empat mesin catur secara luring di Linux x86-64."""
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BUNDLE = ROOT / "linux-x86_64"
BASE = Path(".local/share/catur")
ENGINES = {"ethereal": "ethereal-chess", "toga": "toga2", "glaurung": "glaurung",
           "stockfish": "stockfish"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(stage, home):
    app = stage / BASE
    binaries = {"chess-tui.xz": "chess-tui", "bot-setup": "bot-setup",
                "libfathom.so.1.xz": "engines/lib/x86_64-linux-gnu/libfathom.so.1"}
    for name in ENGINES.values():
        binaries[name + ".xz"] = "engines/games/" + name
    sums = {name: checksum for checksum, name in
            (line.split() for line in (BUNDLE / "SHA256SUMS").read_text().splitlines())}
    for name, relative in binaries.items():
        source = BUNDLE / name
        if digest(source) != sums.get(name):
            raise ValueError(f"SHA-256 tidak cocok untuk {name}")
        target = app / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".xz":
            with lzma.open(source) as compressed, target.open("xb") as output:
                shutil.copyfileobj(compressed, output)
        else:
            shutil.copyfile(source, target)
        target.chmod(0o700)
    for name in ("catur", "bot/uci", "lawan.py", "LICENSE", "bot-setup.c"):
        target = app / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, target)
        target.chmod(0o700 if name in ("bot/uci", "catur") else 0o600)
    for name in ENGINES:
        (app / "bot" / name).symlink_to("uci")
    (stage / ".local/bin").mkdir()
    (stage / ".local/bin/catur").symlink_to("../share/catur/catur")
    # A clean profile checks the loader and libraries without touching the user's files.
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([app / "chess-tui", "--version"], cwd=profile, check=True,
                       env={"HOME": profile, "XDG_CONFIG_HOME": profile}, timeout=10)
    config = stage / ".config/chess-tui"
    config.mkdir(parents=True)
    shutil.copyfile(ROOT / "skins.json", config / "skins.json")
    engine = home / BASE / "bot/ethereal"
    if any(c.isspace() for c in str(engine)):
        engine = Path("bot/ethereal")
    (config / "config.toml").write_text(
        "engine_path = " + json.dumps(str(engine), ensure_ascii=False) + '\n'
        'display_mode = "CUSTOM"\nlog_level = "OFF"\nbot_depth = 20\nbot_difficulty = 3\n'
        'selected_skin_name = "Midnight"\nsound_enabled = false\n'
        'animations_enabled = true\nkitty_graphics_enabled = false\n', encoding="utf-8")


def install(home):
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
        raise ValueError("Paket catur memerlukan Linux x86-64. Lihat apps/catur/README.md.")
    if sys.version_info < (3, 11):
        raise ValueError("Gunakan Python 3.11 atau lebih baru.")
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        stage = Path(tmp)
        prepare(stage, home)
        backup = None
        for src in sorted(stage.rglob("*")):
            rel = src.relative_to(stage)
            dest = home / rel
            if src.is_dir():
                if dest.is_symlink():
                    raise ValueError(f"Periksa tautan direktori {dest}")
                dest.mkdir(mode=0o700, exist_ok=True)
                continue
            exists = dest.is_symlink() or dest.exists()
            if exists and rel.parts[0] == ".config":
                continue  # Preserve themes, engine choice and any account tokens.
            if dest.is_symlink() and src.is_symlink() and os.readlink(dest) == os.readlink(src):
                continue
            if exists and not dest.is_symlink():
                if not dest.is_file():
                    raise ValueError(f"Tujuan bukan berkas biasa di {dest}")
                if not src.is_symlink() and digest(src) == digest(dest) and (
                        not os.access(src, os.X_OK) or os.access(dest, os.X_OK)):
                    continue
            if exists:
                if backup is None:
                    state = home / ".local/state/backup"
                    if not state.resolve().is_relative_to(home):
                        raise ValueError("Direktori cadangan di luar home")
                    state.mkdir(parents=True, exist_ok=True)
                    backup = Path(tempfile.mkdtemp(prefix="before-restore-catur-", dir=state))
                    print(f"Salinan catur lama di {backup}")
                saved = backup / rel
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved, follow_symlinks=False)
            os.replace(src, dest)
    print("Catur siap. Jalankan catur bot atau catur --help.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--install-deps", action="store_true", help="Kompatibilitas restore.py. Catur selalu luring.")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        install(args.home.expanduser().resolve())
    except (ValueError, OSError, EOFError, lzma.LZMAError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Gagal memasang catur: {exc}\n")
