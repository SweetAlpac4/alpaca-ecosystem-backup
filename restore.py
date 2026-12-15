#!/usr/bin/python3
"""Pilih bagian backup Linux yang ingin dipulihkan."""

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
TERMINAL = {
    "ghostty": "Konfigurasi Ghostty, tema dan perintah latar",
    "pinfetch": "Panel atas, tmux dan integrasi .zshrc",
    "kota": "Animasi kota dan cuaca opsional",
    "sonora": "Panel musik Spotify untuk Sonora",
    "pintasan": "Katalog pintasan dan bantuan F1",
}
APPS = {
    "catur": "Chess TUI, empat bot offline, tema dan replay",
    "nonton": "Pemutar video mpv",
    "web": "Browser teks dan opsi Firefox",
    "wa": "WhatsApp dan pemilih emoji",
}
COMPONENTS = {**TERMINAL, **APPS}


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


def restore_terminal(selected):
    home = Path.home()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    bin_dir = home / ".local/bin"
    rc = None
    files = {}
    for name in selected:
        root = ROOT / "terminal" / name
        destinations = {
            "bin": bin_dir,
            "config": config / ("ghostty" if name == "ghostty" else "pinfetch"),
            "runtime": data / "kitty-pinfetch",
        }
        for directory, destination in destinations.items():
            source = root / directory
            for item in source.rglob("*"):
                if item.name == "cuaca.json" or item.is_symlink():
                    continue
                if item.is_file() and "__pycache__" not in item.parts:
                    files[destination / item.relative_to(source)] = item.read_bytes()
        if name == "ghostty":
            files[config / "pinfetch/latar.tmux.conf"] = (root / "latar.tmux.conf").read_bytes()

    if "pinfetch" in selected:
        sys.path.insert(0, str(ROOT / "terminal/pinfetch/runtime"))
        from pinfetch import paths, setup_files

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
        if path == config / "ghostty/auto/latar.ghostty" and target.is_file():
            continue
        mode = 0o755 if path.parent == bin_dir else 0o644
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
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--only", nargs="+", action="extend", choices=(*COMPONENTS, "terminal"),
                       metavar="NAMA", help="Satu atau beberapa modul, misalnya --only catur web")
    group.add_argument("--all", action="store_true", help="Pulihkan semua modul")
    group.add_argument("--list", action="store_true", help="Lihat modul yang tersedia")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan rencana tanpa menulis berkas")
    parser.add_argument("--install-deps", action="store_true",
                        help="Izinkan pemasangan dependensi aplikasi melalui jaringan")
    parser.add_argument("--home", type=Path,
                        help="Pulihkan ke direktori lain untuk uji coba")
    args = parser.parse_args()
    if not args.only and not args.all:
        for name, description in COMPONENTS.items():
            print(f"{name:10} {description}")
        print(f"terminal   Gabungan {', '.join(TERMINAL)}")
        print("\nContoh: ./restore.py --only catur web   atau   ./restore.py --all")
        return
    selected = set(COMPONENTS if args.all else args.only)
    if "terminal" in selected:
        selected.remove("terminal")
        selected.update(TERMINAL)
    home = (args.home or Path.home()).expanduser().resolve()
    print(f"Tujuan: {home}", flush=True)
    for name in COMPONENTS:
        if name not in selected:
            continue
        folder = ("terminal/" if name in TERMINAL else "apps/") + name
        if not (ROOT / folder).is_dir():
            parser.error(f"Folder {folder} belum ada. Coba git sparse-checkout add {folder}")
        print(f"  {folder} — {COMPONENTS[name]}", flush=True)
    if args.dry_run:
        return
    if args.home:
        home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(home)
        for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                     "XDG_CACHE_HOME", "ZDOTDIR", "PLAYWRIGHT_BROWSERS_PATH"):
            os.environ.pop(name, None)
    terminal = [name for name in TERMINAL if name in selected]
    if terminal:
        restore_terminal(terminal)
        print("Modul terminal siap. Buka sesi baru untuk memuat perubahan.", flush=True)
    failed = []
    for app in APPS:
        if app not in selected:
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
