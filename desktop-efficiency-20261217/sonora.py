"""Sonora remote controls and the picker data exposed by its Flatpak CLI."""

from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sqlite3
import subprocess

from gi.repository import Gio, GLib


FLATPAK_RUN = ("/usr/bin/flatpak", "run")
APP_ID = "io.github.nolight132.sonora"
PLAYER = "org.mpris.MediaPlayer2.Player"
NOT_RUNNING = "Sonora belum berjalan"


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
            return None, NOT_RUNNING
        return None, "Menunggu respons Sonora…"


def launch_sonora():
    # Keep the player out of the pane's foreground process group on hangup.
    Gio.Subprocess.new(("/usr/bin/setsid", *FLATPAK_RUN, APP_ID),
                       Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)


def cli(*args):
    # Remote commands talk to the running player. A missing document portal
    # mount would otherwise prevent Flatpak from even starting the CLI.
    command = [*FLATPAK_RUN, "--no-documents-portal", APP_ID, "--json", *args]
    try:
        timeout = 62 if args[0] == "play" else 18
        proc = subprocess.run(command, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Sonora terlalu lama merespons") from None
    if proc.returncode == 3:
        raise RuntimeError("Buka Sonora dahulu dengan o")
    if proc.returncode:
        raise RuntimeError("Perintah gagal. Coba lagi di Sonora")
    if args[0] != "play" and proc.stdout.strip():
        return json.loads(proc.stdout)


def _letter_spaced(text):
    parts = text.split()
    return len(parts) >= 8 and sum(len(p) == 1 for p in parts) >= len(parts) * 0.7


def _cached_lines(track_id):
    cache = Path.home() / ".var/app" / APP_ID / "cache/sonora/cache.sqlite"
    try:
        with closing(sqlite3.connect(cache.as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
            row = db.execute("SELECT value FROM lyrics WHERE key=?",
                             (f"spotify:{track_id}:lyrics",)).fetchone()
        if row:
            for hit in json.loads(row[0])["hits"]:
                lines = hit["lyrics"].get("Synced", {}).get("lines", [])
                for line in lines:
                    text = line["text"]
                    if text and not _letter_spaced(text):
                        yield text
    except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
        # The cache is optional and its schema is owned by Sonora.
        return


def _word_spacing(text, references):
    # Providers can split the same phrase across different timestamps.
    # Only borrow word boundaries from an exact match or a whole-word suffix.
    compact = "".join(text.split())
    letters = [i for i, char in enumerate(compact) if char.isalnum()]
    key = "".join(compact[i] for i in letters).lower()
    if not key or len(key) != len(letters):
        return text
    for reference in references:
        words = ["".join(c for c in w if c.isalnum()).lower() for w in reference.split()]
        offset = len(key)
        breaks = []
        for word in reversed(words):
            if not word:
                continue
            if not key.endswith(word, 0, offset):
                break
            offset -= len(word)
            if offset == 0:
                for i in breaks:
                    compact = compact[:i] + " " + compact[i:]
                return compact
            breaks.append(letters[offset])
    return text


def lyrics(track_url):
    data = cli("lyrics")
    rows = data.get("lines", [])
    for row in rows:
        # Sonora attaches the reading to the original timed line.
        reading = row.get("romanized")
        text = reading.strip() if isinstance(reading, str) else ""
        row["text"] = " ".join((text or row.get("text") or "").split())
    spaced = [row for row in rows if _letter_spaced(row["text"])]
    track = re.search(r"(?:spotify:track:|/track/)([A-Za-z0-9]{22})(?:[/?#]|$)", track_url)
    if spaced and track:
        references = list(dict.fromkeys(_cached_lines(track[1])))
        for row in spaced:
            row["text"] = _word_spacing(row["text"], references)
    return data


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
