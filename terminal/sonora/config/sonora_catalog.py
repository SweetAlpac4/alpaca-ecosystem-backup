"""Headless metadata only. No audio, account changes or player-control API."""
from contextlib import closing
import json
import sqlite3
from gi.repository import Gio, GLib

from sonora_soloist import FLATPAK, URI, IMAGE


def fetch_cover(player, url):
    """Read one original image on the existing GLib loop, with no worker or redirects."""
    from gi.repository import Soup
    if not IMAGE.fullmatch(url):
        return
    limit = 8 << 20
    request = player.request = Gio.Cancellable()
    message = Soup.Message.new("GET", url)
    message.add_flags(Soup.MessageFlags.NO_REDIRECT)
    blob = bytearray()

    def read(stream):
        stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, request, received)

    def received(stream, result):
        try:
            chunk = stream.read_bytes_finish(result).get_data()
            if request.is_cancelled() or len(blob) + len(chunk) > limit:
                stream.close(None)
                return
            if chunk:
                blob.extend(chunk)
                read(stream)
                return
            stream.close(None)
            if player.cover != url or not blob.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
                return
            target = player.cache / (url.split("/")[-1] + ".cover")
            target.write_bytes(blob)
        except (GLib.Error, OSError):
            if not stream.is_closed():
                stream.close_async(GLib.PRIORITY_DEFAULT, None, None)
            return
        player.art = target
        player.meta["mpris:artUrl"] = target.as_uri()
        player.changed()

    def opened(session, result):
        try:
            stream = session.send_finish(result)
            if (request.is_cancelled() or message.get_status() != 200
                    or message.get_response_headers().get_content_length() > limit):
                stream.close(None)
                return
            read(stream)
        except GLib.Error:
            return

    player.session.send_async(message, GLib.PRIORITY_DEFAULT, request, opened)


def cached_lyrics(link):
    match = URI.fullmatch(link)
    cache = FLATPAK / "cache/sonora/cache.sqlite"
    empty = {"state":"ready", "lines":[]}
    if not match or match[1] != "track" or not cache.is_file():
        return empty
    try:
        with closing(sqlite3.connect(cache.as_uri()+"?mode=ro", uri=True, timeout=.1)) as db:
            row = db.execute("SELECT value FROM lyrics WHERE key=? AND length(CAST(value AS BLOB))<=?",
                             ("spotify:"+match[2]+":lyrics", 1 << 20)).fetchone()
        if row:
            for hit in json.loads(row[0]).get("hits", []):
                lyric = hit["lyrics"]
                if "Synced" in lyric:
                    lines = []
                    for entry in lyric["Synced"]["lines"][:4096]:
                        t = entry["start"]
                        text = (entry.get("romanized") or {}).get("text") or entry["text"]
                        lines.append(dict(text=text, start_ms=t["secs"]*1000+t["nanos"]//1000000))
                    if lines:
                        return dict(state="ready", lines=lines)
                if "Plain" in lyric:
                    text = lyric["Plain"]["text"]
                    return dict(state="ready", lines=[dict(text=l) for l in text.splitlines()[:4096]])
    except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
        pass
    return empty


def choices(mode, query, cancelled):
    from sonora_oauth import catalog
    return catalog(mode, query, cancelled)
