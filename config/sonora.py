"""Sonora remote controls and the picker data exposed by its Flatpak CLI."""

from dataclasses import dataclass
import json
import re
import subprocess

from gi.repository import Gio, GLib


COMMAND = ("/usr/bin/flatpak", "run", "io.github.nolight132.sonora")
PLAYER = "org.mpris.MediaPlayer2.Player"


def call(bus, interface, method, parameters=None):
    return bus.call_sync("org.mpris.MediaPlayer2.sonora", "/org/mpris/MediaPlayer2",
                         interface, method, parameters, None,
                         Gio.DBusCallFlags.NO_AUTO_START, 700, None)


def get_status(bus):
    if bus is None:
        return None, "D-Bus sesi tidak tersedia"
    try:
        result, = call(bus, "org.freedesktop.DBus.Properties", "GetAll",
                       GLib.Variant("(s)", (PLAYER,))).unpack()
        return result, ""
    except GLib.Error as error:
        remote = Gio.DBusError.get_remote_error(error)
        if remote in ("org.freedesktop.DBus.Error.ServiceUnknown",
                      "org.freedesktop.DBus.Error.NameHasNoOwner"):
            return None, "Sonora belum berjalan"
        return None, "Menunggu respons Sonora…"


def launch_sonora():
    Gio.Subprocess.new(COMMAND, Gio.SubprocessFlags.STDOUT_SILENCE |
                       Gio.SubprocessFlags.STDERR_SILENCE)


def cli(*args):
    try:
        timeout = 62 if args[0] == "play" else 18
        proc = subprocess.run([*COMMAND, "--json", *args], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Sonora terlalu lama merespons") from None
    if proc.returncode == 3:
        raise RuntimeError("Buka Sonora dahulu dengan o")
    if proc.returncode:
        raise RuntimeError("Perintah gagal. Coba lagi di Sonora")
    if args[0] != "play" and proc.stdout.strip():
        return json.loads(proc.stdout)


@dataclass(frozen=True)
class Choice:
    title: str
    subtitle: str
    link: str


def choices(mode, query):
    if query:
        hits = cli("search", "--type", mode, "--limit", "30", "--", query)
        return [Choice(hit["title"], hit.get("by") or "", hit["link"])
                for hit in hits if hit.get("link")]
    if mode == "playlist":
        return [Choice(item["name"], "Milikmu" if item.get("owned") else "Tersimpan",
                       "spotify:playlist:" + item["id"])
                for item in cli("playlist", "list")
                if re.fullmatch(r"[A-Za-z0-9]{22}", item["id"])]
    tracks = [item["track"] for item in cli("queue").get("upcoming", [])]
    return [Choice(track["title"], ", ".join(track["artists"]),
                   "spotify:track:" + track["id"])
            for track in tracks if re.fullmatch(r"[A-Za-z0-9]{22}", track.get("id") or "")]


def play(choice):
    cli("play", "--", choice.link)
