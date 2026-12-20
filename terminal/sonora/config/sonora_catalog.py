"""Headless metadata only. No audio, account changes or player-control API."""
from contextlib import closing, contextmanager
import json
import sqlite3
from gi.repository import Gio, GLib

from sonora_soloist import FLATPAK, URI, IMAGE


COVER_LIMIT = 8 << 20


def fetch_cover(player, url):
    """Read one original image on the existing GLib loop, with no worker or redirects."""
    from gi.repository import Soup
    if not IMAGE.fullmatch(url):
        return
    request = player.request = Gio.Cancellable()
    message = Soup.Message.new("GET", url)
    message.add_flags(Soup.MessageFlags.NO_REDIRECT)

    def opened(session, result):
        try:
            stream = session.send_finish(result)
            if (request.is_cancelled() or message.get_status() != 200
                    or message.get_response_headers().get_content_length() > COVER_LIMIT):
                stream.close(None)
                return
            CoverRead(player, url, request).read(stream)
        except GLib.Error:
            return

    player.session.send_async(message, GLib.PRIORITY_DEFAULT, request, opened)


class CoverRead:
    """Only the pending GIO operation owns the callback and its buffer."""

    def __init__(self, player, url, request):
        self.player, self.url, self.request = player, url, request
        self.blob = bytearray()

    def read(self, stream):
        stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, self.request, self.received)

    def received(self, stream, result):
        player, url, request, blob = self.player, self.url, self.request, self.blob
        try:
            chunk = stream.read_bytes_finish(result).get_data()
            if request.is_cancelled() or len(blob) + len(chunk) > COVER_LIMIT:
                stream.close(None)
                return
            if chunk:
                blob.extend(chunk)
                self.read(stream)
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



# Shared by lyric jobs for this daemon only.
_retry_after = 0.0


@contextmanager
def cancellable_http(conn, cancelled):
    token = getattr(cancelled, "cancellable", None)
    if token is None:
        yield
        return
    from socket import SHUT_RDWR

    # Connection setup still uses resolver and socket timeouts. Retain the
    # established socket even if HTTPResponse later takes its file handle.
    if cancelled.is_set():
        raise OSError("request cancelled")
    conn.connect()
    sock = conn.sock

    def interrupt(*_):
        try:
            sock.shutdown(SHUT_RDWR)
        except OSError:
            pass

    handler = token.connect(interrupt)
    try:
        if cancelled.is_set():
            raise OSError("request cancelled")
        yield
    finally:
        token.disconnect(handler)


def independent_lyrics(meta, link, cancelled=None):
    """Opt in per machine. Only the daemon's current track is retained."""
    from pathlib import Path
    import os
    import time

    from http.client import HTTPException, HTTPSConnection
    global _retry_after
    empty = {"state": "ready", "lines": []}
    config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config") / "alpaca-sonora/lyrics"
    if (meta.get("xesam:url") != link or not link.startswith("spotify:track:")
            or time.monotonic() < _retry_after or not config.is_file()):
        return empty
    try:
        with config.open("rb") as source:
            if source.read(16).strip() != b"lrclib":
                return empty
        title, artists = meta["xesam:title"], meta["xesam:artist"]
        album, seconds = meta["xesam:album"], round(meta["mpris:length"]/1e6)
        if not (title and artists and album and seconds > 0) or title == link:
            return empty
        if cancelled and cancelled.is_set():
            return empty
        from urllib.parse import urlencode
        from sonora_local import parse_lyrics
        query = urlencode(dict(track_name=title, artist_name=artists[0], album_name=album, duration=seconds))
        with closing(HTTPSConnection("lrclib.net", timeout=5)) as conn, cancellable_http(conn, cancelled):
            conn.request("GET", "/api/get?"+query, headers={"User-Agent": "Alpaca-Sonora/1.0"})
            with conn.getresponse() as reply:
                if reply.status in (429, 503):
                    delay = reply.getheader("Retry-After", "")
                    _retry_after = time.monotonic() + (max(60, int(delay)) if delay.isdecimal() else 300)
                if reply.status == 404:
                    return dict(empty, cacheable=True)
                if reply.status != 200 or reply.headers.get_content_type() != "application/json":
                    return empty
                data = reply.read((512 << 10)+1)
        if len(data) > 512 << 10 or (cancelled and cancelled.is_set()):
            return empty
        record = json.loads(data)
        text = record.get("syncedLyrics") or record.get("plainLyrics")
        if isinstance(text, str) and len(text.encode()) <= 256 << 10:
            return parse_lyrics(text.splitlines())
    except (OSError, ValueError, TypeError, IndexError, KeyError, AttributeError, RuntimeError, HTTPException):
        pass
    return empty


def choices(mode, query, cancelled):
    from sonora_oauth import catalog
    return catalog(mode, query, cancelled)
