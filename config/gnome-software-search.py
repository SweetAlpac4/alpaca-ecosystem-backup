#!/usr/bin/python3
"""Atur pencarian katalog GNOME Software dari menu Super pengguna."""

import argparse
from gi.repository import Gio

SCHEMA = "org.gnome.desktop.search-providers"
PROVIDER = "org.gnome.Software.desktop"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("disable", "enable", "status"), nargs="?", default="status")
    args = parser.parse_args()
    source = Gio.SettingsSchemaSource.get_default()
    if not source or not source.lookup(SCHEMA, True):
        raise SystemExit("Skema pencarian GNOME tidak tersedia.")
    settings = Gio.Settings.new(SCHEMA)
    before = settings.get_strv("disabled")
    after = before.copy()
    if args.action == "disable" and PROVIDER not in before:
        after.append(PROVIDER)
    elif args.action == "enable":
        after = [item for item in before if item != PROVIDER]
    if after != before:
        if not settings.set_strv("disabled", after):
            raise SystemExit("Pengaturan pencarian GNOME tidak dapat diubah.")
        Gio.Settings.sync()
    if settings.get_boolean("disable-external"):
        print("Pencarian eksternal GNOME dinonaktifkan secara global.")
    elif PROVIDER in settings.get_strv("disabled"):
        print("Katalog GNOME Software dinonaktifkan di pencarian Super.")
    else:
        print("Katalog GNOME Software diizinkan di pencarian Super.")


if __name__ == "__main__":
    main()
