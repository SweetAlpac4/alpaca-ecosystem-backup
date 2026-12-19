"""Headless metadata only. No audio, account changes or player-control API."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
from gi.repository import GLib

from sonora_soloist import FLATPAK, URI, IMAGE


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch_cover(player, url):
    """Keep one complete image. Skip oversized covers instead of resampling."""
    from concurrent.futures import ThreadPoolExecutor
    if not IMAGE.fullmatch(url):
        return
    if not hasattr(player, "loader"):
        player.loader = ThreadPoolExecutor(max_workers=1)
    if getattr(player, "request", None):
        player.request.cancel()

    def load():
        with build_opener(ProxyHandler({}), NoRedirect).open(url, timeout=5) as response:
            blob = response.read((8 << 20)+1)
            if len(blob) <= 8 << 20 and blob.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
                return blob

    def publish(task):
        if player.closed or task is not player.request or task.cancelled() or task.exception():
            return
        blob = task.result()
        if not blob or player.cover != url:
            return
        target = player.cache / (url.split("/")[-1] + ".cover")
        try:
            target.write_bytes(blob)
        except OSError:
            return
        player.art = target
        player.meta["mpris:artUrl"] = target.as_uri()
        player.changed()

    player.request = player.loader.submit(load)
    player.request.add_done_callback(lambda future: GLib.idle_add(publish, future))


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
