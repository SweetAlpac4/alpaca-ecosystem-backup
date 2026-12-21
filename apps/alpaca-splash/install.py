#!/usr/bin/python3
"""Restore the GNOME extension from the independent Alpaca Splash repository."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SOURCE = "https://github.com/SweetAlpac4/alpaca-splash.git"
REVISION = "a36c115db83032c568a8626b21e89768cb57c079"


def install(home, source, revision, config):
    with tempfile.TemporaryDirectory(prefix="alpaca-splash-restore-") as temporary:
        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "credential.https://github.com.helper=!gh auth git-credential", *args],
                cwd=temporary, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), text=True).strip()
        git("init", "-q")
        git("remote", "add", "origin", source)
        git("fetch", "--no-tags", "--depth=1", "origin", revision)
        commit = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
        if re.fullmatch(r"[0-9a-fA-F]{40}", revision) and commit != revision.lower():
            raise ValueError("SHA tidak sesuai")
        git("checkout", "-q", "--detach", commit)
        command = [sys.executable, "-B", "install.py"]
        if home:
            command.extend(["--home", str(home)])
        print(f"Alpaca Splash @ {commit}", flush=True)
        subprocess.run(command, cwd=temporary, check=True)
        if config:
            subprocess.run([*command, "--restore-config", str(config)], cwd=temporary, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path)
    parser.add_argument("--install-deps", action="store_true")
    parser.add_argument("--rev", default=os.environ.get("ALPACA_SPLASH_REV") or REVISION)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", args.rev) or ".." in args.rev:
        raise ValueError("Revisi tidak valid")
    local = os.environ.get("ALPACA_SPLASH_SOURCE")
    if local:
        path = Path(local)
        if not path.is_absolute() or not path.is_dir():
            raise ValueError("ALPACA_SPLASH_SOURCE harus menunjuk ke repository Git lokal")
        source = str(path)
    elif args.install_deps:
        source = SOURCE
    else:
        print("Alpaca Splash dilewati. Gunakan --install-deps atau ALPACA_SPLASH_SOURCE untuk memulihkan.")
        return
    config = os.environ.get("ALPACA_SPLASH_CONFIG")
    config_path = Path(config).expanduser().resolve(strict=True) if config else None
    if config_path and not config_path.is_file():
        raise ValueError("ALPACA_SPLASH_CONFIG harus menunjuk ke berkas JSON")
    install(args.home, source, args.rev, config_path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Pemulihan Alpaca Splash gagal: {exc}") from exc
