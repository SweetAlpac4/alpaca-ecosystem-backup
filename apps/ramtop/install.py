#!/usr/bin/python3
"""Pulihkan Ramtop dan daftarkan pintasan di sesi GNOME pengguna."""

import argparse
import os
import platform
from pathlib import Path
import shlex
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
BINDING = "<Control><Alt>m"


def launcher():
    libc, version = platform.libc_ver()
    if (platform.system() == "Linux" and platform.machine() == "x86_64"
            and libc == "glibc" and tuple(map(int, version.split(".")[:2])) >= (2, 36)):
        return ROOT / "rust/ramtop"
    return ROOT / "ramtop"


def install_launcher(home):
    source = launcher()
    target = home / ".local/bin/ramtop"
    if not target.parent.resolve().is_relative_to(home):
        raise ValueError("Direktori peluncur di luar home")
    if target.is_symlink() or target.exists():
        if not target.is_symlink():
            if not target.is_file():
                raise ValueError(f"Tujuan bukan berkas: {target}")
            if target.read_bytes() == source.read_bytes() and os.access(target, os.X_OK):
                return target
        base = home / ".local/state/backup"
        if not base.resolve().is_relative_to(home):
            raise ValueError("Direktori cadangan di luar home")
        base.mkdir(parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix="before-restore-ramtop-", dir=base))
        saved = backup / target.relative_to(home)
        saved.parent.mkdir(parents=True)
        shutil.copy2(target, saved, follow_symlinks=False)
        print(f"Salinan peluncur lama di {saved}")

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        staged = Path(staging) / target.name
        shutil.copyfile(source, staged)
        staged.chmod(0o755)
        staged.replace(target)
    return target


def register_shortcut(target):
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gio, Gtk
    except (ImportError, ValueError):
        return "Pasang dependensi GTK di REQUIREMENTS.md lalu ulangi pemulihan Ramtop."

    schemas = Gio.SettingsSchemaSource.get_default()
    if not schemas:
        return "Skema pengaturan GNOME belum tersedia."
    schema = schemas.lookup(MEDIA_KEYS, True)
    custom = schemas.lookup(MEDIA_KEYS + ".custom-keybinding", True)
    if not schema or not custom:
        return "Skema pintasan GNOME belum tersedia."

    settings = Gio.Settings.new_full(schema, None, None)
    paths = settings.get_strv("custom-keybindings")
    path = schema.get_path() + "custom-keybindings/ramtop/"
    command = shlex.quote(str(target))
    key = Gtk.accelerator_parse(BINDING)
    for existing in paths:
        entry = Gio.Settings.new_full(custom, None, existing)
        binding = entry.get_string("binding")
        if entry.get_string("command") == command:
            return f"Pintasan Ramtop sudah terdaftar ({binding})."
        if existing == path or Gtk.accelerator_parse(binding) == key:
            return "Pintasan GNOME sudah digunakan. Pilih tombol lain untuk Ramtop di Pengaturan."

    if not settings.is_writable("custom-keybindings"):
        raise ValueError("Daftar pintasan GNOME terkunci")
    entry = Gio.Settings.new_full(custom, None, path)
    entry.delay()
    if not (entry.set_string("name", "Ramtop") and
            entry.set_string("command", command) and
            entry.set_string("binding", BINDING)):
        raise ValueError("Pengaturan pintasan Ramtop terkunci")
    if custom.has_key("enable-in-lockscreen") and not entry.set_boolean("enable-in-lockscreen", False):
        raise ValueError("Pengaturan layar kunci Ramtop terkunci")
    entry.apply()
    if not settings.set_strv("custom-keybindings", [*paths, path]):
        raise ValueError("Daftar pintasan GNOME terkunci")
    Gio.Settings.sync()
    return "Ctrl+Alt+M terdaftar untuk Ramtop."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, help="Salin peluncur saja ke direktori tujuan")
    parser.add_argument("--install-deps", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    target = install_launcher((args.home or Path.home()).expanduser().resolve())
    print(f"Peluncur Ramtop di {target}")
    if args.home:
        return
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if "GNOME" not in desktop or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        print("Atur pintasan Ctrl+Alt+M di pengaturan keyboard desktop untuk menjalankan Ramtop.")
        return
    print(register_shortcut(target))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pemulihan Ramtop gagal: {exc}") from exc
