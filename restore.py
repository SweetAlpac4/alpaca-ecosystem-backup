#!/usr/bin/python3
"""Pulihkan terminal Ghostty, nonton, web dan wa di Linux."""

import argparse
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "runtime"))
APPS = ("nonton", "web", "wa")


STARTUP = '''if [[ -o interactive && -t 0 && -t 1 && -x "$HOME/.local/bin/pinfetch" &&
      ( "${TERM_PROGRAM:-}" == ghostty || "${TERM:-}" == xterm-ghostty ) &&
      -z "${TMUX:-}" && -z "${TMUX_PANE:-}" ]]; then
  SHELL="${commands[zsh]}" PATH="$HOME/.local/bin:$PATH" "$HOME/.local/bin/pinfetch" ghostty
fi
'''


def zsh_config(rc, setup_files):
    text = rc.read_text() if rc.exists() else ""
    if '"$HOME/.local/bin/pinfetch" ghostty' not in text:
        text = STARTUP + "\n" + text
    # Keep the user's other settings and the upstream fv shortcut.
    add_bin = '(( ${path[(Ie)$HOME/.local/bin]} )) || export PATH="$HOME/.local/bin:$PATH"'
    block = f"{setup_files.START}\n{add_bin}\n{setup_files.shell_line('zsh')}\n{setup_files.END}\n"
    if setup_files.BLOCK.search(text):
        return setup_files.BLOCK.sub(lambda _: "\n" + block, text)
    return text.rstrip("\n") + "\n\n" + block


def restore_terminal():
    from pinfetch import paths, setup_files

    # Read the complete snapshot before replacing any installed file.
    files = {}
    for directory, destination in [
        ("config", paths.CONFIG_DIR),
        ("ghostty", paths.CONFIG_DIR.parent / "ghostty"),
        ("runtime", paths.DATA_DIR),
        ("bin", paths.BIN_DIR),
    ]:
        source = ROOT / directory
        for item in source.rglob("*"):
            if item.name == "cuaca.json" or item.is_symlink():
                continue
            if item.is_file() and "__pycache__" not in item.parts:
                files[destination / item.relative_to(source)] = item.read_bytes()

    files[paths.DATA_DIR / "assets/sample.gif"] = files[paths.CONFIG_DIR / "images/sample.gif"]
    files[paths.LAUNCHER] = setup_files.LAUNCHER_TEXT.format(data=str(paths.DATA_DIR)).encode()
    init = (paths.PACKAGE_DIR / "shell/init.zsh").read_text()
    files[paths.SHELL_DIR / "init.zsh"] = init.replace("@PINFETCH@", str(paths.LAUNCHER)).encode()
    rc = paths.RC_FILES["zsh"]
    files[rc] = zsh_config(rc, setup_files).encode()

    backup = None
    for path, content in files.items():
        target = path.resolve()
        if not target.is_relative_to(Path.home().resolve()):
            raise ValueError(f"Tujuan di luar direktori pengguna: {target}")
        # A subsequent restore keeps the pattern chosen with the latar command.
        if path == paths.CONFIG_DIR.parent / "ghostty/auto/latar.ghostty" and target.is_file():
            continue
        mode = 0o755 if path.parent == paths.BIN_DIR else 0o644
        if target.exists():
            current = stat.S_IMODE(target.stat().st_mode)
            if path == rc:
                mode = current
            if target.read_bytes() == content and (mode != 0o755 or current & 0o100):
                continue
            if backup is None:
                base = Path.home() / ".local/state/backup"
                base.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix="before-restore-", dir=base))
                print(f"Salinan berkas lama di {backup}", flush=True)
            saved = backup / path.relative_to(Path.home())
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as staging:
            staged = Path(staging) / target.name
            staged.write_bytes(content)
            staged.chmod(mode)
            os.replace(staged, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=("terminal", *APPS),
                        help="Pulihkan satu bagian saja")
    parser.add_argument("--install-deps", action="store_true",
                        help="Izinkan pemasangan dependensi aplikasi melalui jaringan")
    parser.add_argument("--home", type=Path,
                        help="Pulihkan ke direktori lain untuk uji coba")
    args = parser.parse_args()
    if args.home:
        home = args.home.expanduser().resolve()
        home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(home)
        for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                     "XDG_CACHE_HOME", "ZDOTDIR", "PLAYWRIGHT_BROWSERS_PATH"):
            os.environ.pop(name, None)
    if args.only in (None, "terminal"):
        restore_terminal()
        print("Konfigurasi terminal siap. Buka tab Ghostty baru.", flush=True)
    failed = []
    for app in APPS:
        if args.only and app != args.only:
            continue
        command = [sys.executable, "-B", str(ROOT / "apps" / app / "install.py"),
                   "--home", str(Path.home())]
        if args.install_deps:
            command.append("--install-deps")
        print(f"Memulihkan {app}…", flush=True)
        if subprocess.run(command).returncode:
            failed.append(app)
    if failed:
        raise SystemExit("Belum selesai untuk " + ", ".join(failed) +
                         ". Periksa pesan di atas lalu ulangi dengan --only NAMA.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan gagal: {exc}")
