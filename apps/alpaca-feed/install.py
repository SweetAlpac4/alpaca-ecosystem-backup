#!/usr/bin/python3
# Alpaca Git bootstrap v1
"""Restore a trusted revision of the private workstation without vendoring it."""
import argparse
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

REVISION = "c167c7edf484201e21ef63e48a8de7d2e4f317c7"
SOURCE = "https://github.com/SweetAlpac4/alpaca-git.git"
COMMANDS = ("alpaca-git", "alpaca-feed")


def build(home, source, revision):
    with tempfile.TemporaryDirectory(prefix="alpaca-git-") as tmp:
        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "credential.https://github.com.helper=!gh auth git-credential", *args],
                cwd=tmp, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), text=True).strip()
        git("init", "-q")
        git("remote", "add", "origin", source)
        git("fetch", "--no-tags", "--depth=1", "origin", revision)
        sha = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
        if len(revision) == 40 and re.fullmatch("[a-fA-F0-9]+", revision) and sha != revision.lower():
            raise ValueError("SHA tidak sesuai")
        git("checkout", "-q", "--detach", sha)
        print(f"Alpaca Git @ {sha}", flush=True)
        subprocess.run([sys.executable, "-B", "install.py", "--home", str(home)], cwd=tmp, check=True)


def stage(folder, source, revision):
    folder.mkdir(parents=True, exist_ok=True)
    code = Path(__file__).read_text()
    code = code.replace(f'REVISION = "{REVISION}"', f'REVISION = {revision!r}', 1)
    code = code.replace(f'SOURCE = "{SOURCE}"', f'SOURCE = {source!r}', 1)
    for name in COMMANDS:
        path = folder / name
        if path.is_symlink() or (path.exists() and (
                not path.is_file() or path.stat().st_size > 16384 or
                not path.read_bytes().startswith(b"#!/usr/bin/python3\n# Alpaca Git bootstrap v1"))):
            print(f"Pertahankan {path}. Gunakan --install-deps untuk memperbarui.")
            continue
        if path.exists() and path.read_bytes() == code.encode() and os.access(path, os.X_OK):
            continue
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(code.encode())
            os.fchmod(f.fileno(), 0o755)
        os.replace(f.name, path)
        print(f"Peluncur {name} akan mengambil Alpaca Git saat pertama dipakai.")


def main():
    name = Path(__file__).name
    launching = name in COMMANDS
    if launching:
        home = Path(__file__).resolve().parents[2]
        revision, source = REVISION, SOURCE
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("--home", type=Path, default=Path.home())
        parser.add_argument("--install-deps", action="store_true")
        parser.add_argument("--rev", default=os.environ.get("ALPACA_GIT_REV", REVISION))
        args = parser.parse_args()
        home = args.home.expanduser().resolve()
        revision = args.rev
        source = os.environ.get("ALPACA_GIT_SOURCE", SOURCE)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", revision) or ".." in revision:
        raise ValueError("Revisi tidak valid")
    if source != "https://github.com/SweetAlpac4/alpaca-git.git" and not (
            Path(source).is_absolute() and Path(source).is_dir()):
        raise ValueError("Gunakan path absolut ke repository Git lokal")
    folder = home / ".local/bin"
    if not folder.resolve().is_relative_to(home):
        raise ValueError("Folder peluncur di luar home")
    if launching or args.install_deps:
        build(home, source, revision)
        if launching:
            target = folder/name
            if not target.is_file() or target.stat().st_size < 16384:
                raise ValueError("Installer revisi ini tidak menyediakan binary yang diharapkan")
            os.execv(target, [str(target), *sys.argv[1:]])
    else:
        stage(folder, source, revision)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Pemulihan Alpaca Git gagal. Periksa gh auth status dan Cargo. {exc}")
