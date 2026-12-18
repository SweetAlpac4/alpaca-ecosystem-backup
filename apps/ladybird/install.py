#!/usr/bin/python3
"""Salin tema Ladybird tanpa membuka profil atau mengaktifkan unit pengguna."""
import argparse
import hashlib
import platform
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = (
    "assets.py", "sync.py", "tab.py", "template.html", "rest.png", "walk.png",
    "bay-moon.png", "bay-mist.png", "kontur-moon.png", "kontur-mist.png",
    "seigaiha-moon.png", "seigaiha-mist.png",
)
UNITS = ("ladybird-rose.path", "ladybird-rose.service", "ladybird-tab.socket", "ladybird-tab@.service")
CONTROLS = (
    "build.sh", "controls.cpp", "pressure.h", "sleep.h", "controls.json",
    "chatgpt/manifest.json", "chatgpt/conversation.js", "chatgpt/conversation.css", "run",
)
PLUGIN = "plugins/generic/librosecontrols.so"
# Only upgrade previous bundled builds. Keep locally rebuilt Qt plugins.
PREVIOUS_PLUGINS = {
    "042916c9ab38f4b35eaaebe0c82de6ece356892b5975a600be566e02a7ea24e6",
    "cabdafa1ce1061a0bfc67df7da8859e4cc8a5dad7e1ec375c243f643f05a80da",
    "b19f9165daaeab52cfa592f4faf8c3bf4415b933fa9bd1df536aed366d2296e8",
}


def restore(home):
    bin_dir = home / ".local/bin"
    files = {bin_dir / name: ROOT / name for name in ("ladybird-rose", "ladybird-controls")}
    controls = home / ".local/share/ladybird-rose/controls"
    files.update({controls / name: ROOT / "controls" / name for name in CONTROLS})
    plugin = controls / PLUGIN
    if platform.machine() == "x86_64" and (
        not plugin.exists() or (plugin.resolve() == plugin and plugin.is_file()
                                and hashlib.sha256(plugin.read_bytes()).hexdigest() in PREVIOUS_PLUGINS)
    ):
        files[plugin] = ROOT / "controls" / PLUGIN
    files.update({home / ".local/share/ladybird-rose" / name: ROOT / "rose" / name for name in ASSETS})
    files.update({home / ".config/systemd/user" / name: ROOT / "systemd" / name for name in UNITS})
    for target, source in files.items():
        if target.resolve() != target or target.is_symlink():
            raise ValueError(f"Tujuan memakai symlink: {target}")
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Berkas modul tidak tersedia: {source}")
    backup = None
    for target, source in files.items():
        mode = 0o755 if target.parent == bin_dir or target.name in ("build.sh", "run") else 0o644
        if target.exists():
            if target.read_bytes() == source.read_bytes() and (target.stat().st_mode & mode) == mode:
                continue
            if backup is None:
                state = home / ".local/state/backup"
                if not state.resolve().is_relative_to(home):
                    raise ValueError("Direktori cadangan di luar home")
                state.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix="before-restore-ladybird-", dir=state))
                print(f"Salinan tema lama di {backup}")
            saved = backup / target.relative_to(home)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            staged = Path(tmp) / target.name
            shutil.copyfile(source, staged)
            staged.chmod(mode)
            staged.replace(target)
    print("Tema sudah disalin. Tutup Ladybird lalu jalankan ~/.local/bin/ladybird-rose apply.")
    if not (controls / PLUGIN).is_file():
        print(f"Kompilasi plugin tombol dengan {controls / 'build.sh'} sebelum aktivasi.")
    print("Aktifkan tombol ala macOS dengan ~/.local/bin/ladybird-controls apply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--install-deps", action="store_true", help="Tidak perlu mengunduh aset")
    args = parser.parse_args()
    try:
        restore(args.home.expanduser().resolve())
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan Ladybird gagal: {exc}") from exc
