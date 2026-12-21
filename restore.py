#!/usr/bin/python3
"""Pilih bagian backup Linux yang ingin dipulihkan."""

import argparse
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
TERMINAL = {
    "ghostty": "Konfigurasi Ghostty, tema dan perintah latar",
    "pinfetch": "Panel atas, kucing belang tiga, tmux dan startup Zsh",
    "kota": "Animasi kota dan cuaca opsional",
    "sonora": "Panel Sonora, kucing oren, lirik dan spektrum",
    "pintasan": "Katalog pintasan dan bantuan F1",
}
APPS = {
    "catur": "Chess TUI, empat bot offline, tema dan replay",
    "mayrell": "Kit patch tampilan Mayrell untuk Codex CLI 0.177.4",
    "nonton": "Pemutar video mpv",
    "web": "Browser teks dan opsi Firefox",
    "wa": "WhatsApp dan pemilih emoji",
    "ramtop": "Popup RAM kucing piksel dan pintasan Ctrl+Alt+M di GNOME",
    "ladybird": "Tab baru Rosé Pine, sinkronisasi Ghostty dan tombol jendela ala macOS",
    "zapfast": "Palet Ghostty Rosé Pine Moon dan wallpaper Kucing dan Kota untuk ZapFast",
    "alpaca-feed": "Alpaca Git dan Feed dari repo privat (alias alpaca-git)",
    "alpaca-splash": "Splash startup Mayrell untuk GNOME Shell 50 dari repo terpisah",
}
COMPONENTS = {**TERMINAL, **APPS}
GROUPS = {"terminal": TERMINAL, "apps": APPS}


def folder(name):
    return Path("terminal" if name in TERMINAL else "apps") / name


def show_modules():
    number = 0
    for group, modules in GROUPS.items():
        title = "Terminal" if group == "terminal" else "Aplikasi"
        print(f"\n{title}  ·  --only {group}")
        for name, description in modules.items():
            number += 1
            missing = "" if (ROOT / folder(name)).is_dir() else "  [belum diunduh]"
            print(f"  {number:2}  {name:10} {description}{missing}")
    print("\nModul yang dilewati tetap seperti semula.")


def module_name(name):
    return "alpaca-feed" if name == "alpaca-git" else name


def expand(names):
    selected = set()
    for name in names:
        selected.update(GROUPS.get(name, (name,)))
    return selected


def pick():
    show_modules()
    numbers = {str(i): name for i, name in enumerate(COMPONENTS, 1)}
    print("\nPilih nomor atau nama, misalnya 1 2 4 atau terminal catur.")
    print("Ketik semua untuk seluruh modul. Enter kosong untuk batal.")
    while True:
        words = input("Pilihan > ").lower().replace(",", " ").split()
        if not words:
            return set()
        if words == ["semua"]:
            return set(COMPONENTS)
        names = [module_name(numbers.get(word, word)) for word in words]
        unknown = [name for name in names if name not in COMPONENTS and name not in GROUPS]
        if not unknown:
            return expand(names)
        print(f"Pilihan tidak dikenal ({', '.join(unknown)}). Masukkan ulang seluruh pilihan.")


def plan(selected, args, home):
    missing = []
    print(f"\nTujuan  {home}")
    command = ["./restore.py", "--only"]
    for name, description in COMPONENTS.items():
        if name not in selected:
            continue
        command.append(name)
        path = folder(name)
        if not (ROOT / path).is_dir():
            missing.append(str(path))
        print(f"  {path} — {description}")
    if missing:
        raise ValueError("Modul belum diunduh. Jalankan " +
                         shlex.join(["git", "sparse-checkout", "add", *missing]))
    if args.runtime_only:
        command.append("--runtime-only")
        print("Perbarui program panel saja. Konfigurasi, integrasi shell dan gambar tetap.")
    elif "pinfetch" in selected:
        print("Pinfetch memperbarui blok startup Zsh di .zshrc.")
    if "mayrell" in selected:
        print("Mayrell menyalin kit saja. Aktivasi Codex dilakukan terpisah.")
    if "ladybird" in selected:
        print("Tutup Ladybird sebelum aktivasi dengan ladybird-rose apply dan ladybird-controls apply.")
    if "zapfast" in selected:
        print("Keluar penuh dari ZapFast sebelum memulihkan tema.")
    if "ramtop" in selected and not args.home:
        print("Ramtop mendaftarkan Ctrl+Alt+M jika tersedia di sesi GNOME.")
    if "alpaca-splash" in selected:
        if args.alpaca_splash_rev:
            command += ["--alpaca-splash-rev", args.alpaca_splash_rev]
        if args.install_deps or os.environ.get("ALPACA_SPLASH_SOURCE"):
            print("Aktifkan Alpaca Splash lewat GNOME Extensions setelah pemasangan.")
        else:
            print("Alpaca Splash akan dilewati. Gunakan --install-deps atau set ALPACA_SPLASH_SOURCE.")
    if "alpaca-feed" in selected and args.alpaca_git_rev:
        command += ["--alpaca-git-rev", args.alpaca_git_rev]
    if args.home:
        command += ["--home", str(home)]
    if args.install_deps:
        command.append("--install-deps")
        online = [app for app in ("web", "nonton", "alpaca-feed", "alpaca-splash") if app in selected]
        if online:
            print(f"Sumber atau dependensi untuk {', '.join(online)} dapat diunduh melalui jaringan.")
    if args.dry_run or args.pick:
        print("\nPerintah pemasangan")
        print(shlex.join(command))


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


def restore_terminal(selected, *, runtime_only=False):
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
                if runtime_only and directory != "bin" and item.suffix != ".py":
                    continue
                if item.name == "cuaca.json" or item.is_symlink():
                    continue
                if item.is_file() and "__pycache__" not in item.parts:
                    files[destination / item.relative_to(source)] = item.read_bytes()
        if name == "sonora":
            # MPRIS clients resolve DesktopEntry via Gio even when the app is hidden from menus.
            icon = data / "icons/alpacasonora.png"
            desktop = data / "applications/alpacasonora.desktop"
            template = (root / "desktop/alpacasonora.desktop.in").read_text()
            if any(c in str(path) for path in (bin_dir, icon) for c in "\n\r"):
                raise ValueError("Jalur desktop tidak boleh memuat baris baru")
            launcher = str(bin_dir / "spotify-panel").replace("%", "%%")
            for char in ('\\', '"', "`", "$"):
                launcher = launcher.replace(char, "\\" + char)
            files[desktop] = template.replace("@PANEL@", launcher.replace("\\", "\\\\")).replace(
                "@ICON@", str(icon).replace("\\", "\\\\")).encode()
            if not (runtime_only and icon.exists()):
                files[icon] = (root / "desktop/alpacasonora.png").read_bytes()
        if name == "ghostty":
            files[config / "pinfetch/latar.tmux.conf"] = (root / "latar.tmux.conf").read_bytes()

    if "pinfetch" in selected:
        sys.path.insert(0, str(ROOT / "terminal/pinfetch/runtime"))
        from pinfetch import paths, setup_files

        files[paths.LAUNCHER] = setup_files.LAUNCHER_TEXT.format(data=str(paths.DATA_DIR)).encode()
        if not runtime_only:
            files[paths.DATA_DIR / "assets/sample.gif"] = files[paths.CONFIG_DIR / "images/sample.gif"]
            init = (paths.PACKAGE_DIR / "shell/init.zsh").read_text()
            files[paths.SHELL_DIR / "init.zsh"] = init.replace("@PINFETCH@", str(paths.LAUNCHER)).encode()
            rc = paths.RC_FILES["zsh"]
            files[rc] = zsh_config(rc, setup_files).encode()

    # User preferences are initial defaults. Later restores update the programs.
    preferences = {
        config / "ghostty/auto/latar.ghostty",
        config / "pinfetch/config",
        config / "pinfetch/boxes.conf",
    }
    backup = None
    for path, content in files.items():
        # Replacing a launcher must not overwrite whatever its old symlink pointed to.
        target = path.parent.resolve() / path.name if path.parent == bin_dir else path.resolve()
        if not target.is_relative_to(home.resolve()):
            raise ValueError(f"Tujuan di luar direktori pengguna: {target}")
        if path in preferences and target.is_file():
            continue
        mode = 0o755 if path.parent == bin_dir else 0o644
        if target.is_symlink() or target.exists():
            if not target.is_symlink():
                current = stat.S_IMODE(target.stat().st_mode)
                if path == rc:
                    mode = current
                if target.read_bytes() == content and (mode != 0o755 or current & 0o100):
                    continue
            if backup is None:
                base = home / ".local/state/backup"
                if not base.resolve().is_relative_to(home.resolve()):
                    raise ValueError("Direktori cadangan di luar home")
                base.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix="before-restore-", dir=base))
                print(f"Salinan berkas lama di {backup}", flush=True)
            saved = backup / path.relative_to(home)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved, follow_symlinks=False)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as staging:
            staged = Path(staging) / target.name
            staged.write_bytes(content)
            staged.chmod(mode)
            os.replace(staged, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pick", action="store_true", help="Pilih modul melalui menu bernomor")
    group.add_argument("--only", nargs="+", action="extend", type=module_name, choices=(*COMPONENTS, *GROUPS),
                       metavar="NAMA", help="Satu atau beberapa modul, misalnya --only catur web")
    group.add_argument("--all", action="store_true", help="Pulihkan semua modul")
    group.add_argument("--list", action="store_true", help="Lihat modul yang tersedia")
    parser.add_argument("--exclude", nargs="+", action="extend", type=module_name, choices=(*COMPONENTS, *GROUPS),
                        metavar="NAMA", help="Lewati modul atau grup dari --all atau --only")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan rencana tanpa menulis berkas")
    parser.add_argument("--runtime-only", action="store_true",
                        help="Perbarui hanya program Pinfetch dan/atau Sonora tanpa konfigurasi")
    parser.add_argument("--install-deps", action="store_true",
                        help="Izinkan pemasangan dependensi aplikasi melalui jaringan")
    parser.add_argument("--alpaca-git-rev", metavar="REV", default=os.environ.get("ALPACA_GIT_REV"),
                        help="SHA, tag atau branch Alpaca Git yang dipercaya")
    parser.add_argument("--alpaca-splash-rev", metavar="REV", default=os.environ.get("ALPACA_SPLASH_REV"),
                        help="SHA, tag atau branch Alpaca Splash yang dipercaya")
    parser.add_argument("--home", type=Path,
                        help="Pulihkan ke direktori lain untuk uji coba")
    args = parser.parse_args()
    if args.exclude and not (args.all or args.only):
        parser.error("Gunakan --exclude bersama --all atau --only.")
    if args.list:
        show_modules()
        return
    if not (args.all or args.only or args.pick):
        args.pick = sys.stdin.isatty() and sys.stdout.isatty()
        if not args.pick:
            show_modules()
            print("\nBuka menu dengan ./restore.py --pick atau jalankan ./restore.py --only catur web")
            return
    home = (args.home or Path.home()).expanduser().resolve()
    try:
        if args.pick:
            selected = pick()
            if not selected:
                print("Dibatalkan. Tidak ada berkas yang diubah.")
                return
        else:
            selected = set(COMPONENTS) if args.all else expand(args.only)
            selected -= expand(args.exclude or [])
            if not selected:
                parser.error("Tidak ada modul tersisa setelah pengecualian.")
        if args.runtime_only and not selected <= {"pinfetch", "sonora"}:
            parser.error("--runtime-only hanya mendukung pinfetch dan sonora")
        plan(selected, args, home)
        if args.dry_run:
            return
        if args.pick and input("\nPasang pilihan ini? [y/T] ").strip().lower() not in ("y", "ya"):
            print("Dibatalkan. Tidak ada berkas yang diubah.")
            return
    except (EOFError, KeyboardInterrupt):
        print("\nDibatalkan. Tidak ada berkas yang diubah.")
        return
    sys.stdout.flush()
    if args.home:
        home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(home)
        for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                     "XDG_CACHE_HOME", "ZDOTDIR", "PLAYWRIGHT_BROWSERS_PATH"):
            os.environ.pop(name, None)
    terminal = [name for name in TERMINAL if name in selected]
    if terminal:
        restore_terminal(terminal, runtime_only=args.runtime_only)
        print("Modul terminal siap. Buka sesi baru untuk memuat perubahan.", flush=True)
    failed = []
    for app in APPS:
        if app not in selected:
            continue
        command = [sys.executable, "-B", str(ROOT / "apps" / app / "install.py")]
        if app == "alpaca-feed" and args.alpaca_git_rev:
            command.extend(["--rev", args.alpaca_git_rev])
        if app == "alpaca-splash" and args.alpaca_splash_rev:
            command.extend(["--rev", args.alpaca_splash_rev])
        if args.home:
            command.extend(["--home", str(home)])
        if args.install_deps:
            command.append("--install-deps")
        print(f"Memulihkan {app}…", flush=True)
        if subprocess.run(command, check=False).returncode:
            failed.append(app)
    if failed:
        raise SystemExit("Belum selesai untuk " + ", ".join(failed) +
                         ". Periksa pesan di atas lalu ulangi dengan --only NAMA.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan gagal: {exc}")
