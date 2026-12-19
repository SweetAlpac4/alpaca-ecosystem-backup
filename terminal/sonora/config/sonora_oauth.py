"""Optional read-only Web API catalog. Soloist handles playback independently."""
import base64
import hashlib
import getpass
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, ProxyHandler

import gi
from gi.repository import GLib
from sonora import Choice
from sonora_soloist import URI

REDIRECT = "http://127.0.0.1:8989/login"
JUKEBOX_REDIRECT = "http://127.0.0.1:4389/callback"
SCOPES = {"playlist-read-private", "playlist-read-collaborative"}
TOKEN = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1/"
LOCK = threading.Lock()
_access = None


def vault(client=None, refresh=None):
    gi.require_version("Secret", "1")
    from gi.repository import Secret
    schema = Secret.Schema.new("io.github.SweetAlpac4.Sonora", Secret.SchemaFlags.NONE,
                               {"role": Secret.SchemaAttributeType.STRING})
    attrs = {"role": "catalog"}
    if client is not None:
        ok = Secret.password_store_sync(schema, attrs, Secret.COLLECTION_DEFAULT,
                                        "Alpaca Sonora catalog", json.dumps([client, refresh]), None)
        if not ok:
            raise RuntimeError("Keyring tidak tersedia")
    else:
        data = Secret.password_lookup_sync(schema, attrs, None)
        if not data:
            raise RuntimeError("Gunakan URI atau --catalog-login")
        return json.loads(data)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, fields=None, access=None):
    req = Request(url, data=urlencode(fields).encode() if fields else None)
    if access:
        req.add_header("Authorization", "Bearer " + access)
    try:
        with build_opener(ProxyHandler({}), NoRedirect).open(req, timeout=8) as response:
            return json.loads(response.read(2 << 20))
    except (OSError, ValueError):
        raise RuntimeError("Katalog Spotify tidak tersedia") from None


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        args = parse_qs(url.query)
        expected = self.server.redirect
        if self.headers.get("Host") != expected.netloc or url.netloc or url.scheme:
            self.send_error(400)
            return
        if url.path == self.server.start_path:
            self.send_response(302)
            self.send_header("Location", self.server.authorize)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            return
        if (url.path != expected.path or args.get("state") != [self.server.nonce]
                or len(args.get("code", [])) > 1 or self.server.code is not None):
            self.send_error(400)
            return
        self.server.code = "" if "error" in args else args.get("code", [""])[0]
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(b"Return to your terminal. You can close this window.")


def login(*, jukebox=False, client=None):
    import webbrowser
    redirect = JUKEBOX_REDIRECT if jukebox else REDIRECT
    target = urlsplit(redirect)
    if client is None:
        client = getpass.getpass("Spotify Developer Client ID (tanpa secret) > ").strip()
    if not re.fullmatch(r"[a-fA-F0-9]{32}", client):
        raise SystemExit("Client ID tidak valid")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    try:
        with HTTPServer((target.hostname, target.port), Callback) as server:
            server.redirect = target
            server.start_path = "/authorize/" + secrets.token_urlsafe(18)
            server.nonce, server.code, server.timeout = secrets.token_urlsafe(32), None, 1
            server.authorize = "https://accounts.spotify.com/authorize?" + urlencode(dict(
                response_type="code", client_id=client, state=server.nonce, redirect_uri=redirect,
                code_challenge=challenge, code_challenge_method="S256",
                scope=" ".join(sorted(SCOPES)), show_dialog="true"))
            if not webbrowser.open("http://" + target.netloc + server.start_path):
                raise SystemExit("Browser tidak tersedia")
            deadline = time.monotonic()+180
            while server.code is None and time.monotonic() < deadline:
                server.handle_request()
            if not server.code:
                raise SystemExit("Login dibatalkan atau kedaluwarsa")
        result = request(TOKEN, dict(grant_type="authorization_code", code=server.code,
                                     redirect_uri=redirect, client_id=client, code_verifier=verifier))
        if not SCOPES.issubset(result.get("scope", "").split()) or not result.get("refresh_token"):
            raise SystemExit("Izin playlist belum lengkap. Keyring tidak diubah.")
        vault(client, result["refresh_token"])
    except (OSError, GLib.Error, ImportError, ValueError, KeyError, RuntimeError):
        raise SystemExit("Login katalog gagal. Periksa redirect URI dan keyring.") from None
    print("Izin baca katalog tersimpan di keyring.")


def access():
    global _access
    with LOCK:
        if _access and time.monotonic() < _access[1]:
            return _access[0]
        try:
            client, refresh = vault()
            token = request(TOKEN, dict(grant_type="refresh_token", refresh_token=refresh, client_id=client))
            if token.get("refresh_token"):
                vault(client, token["refresh_token"])
            _access = (token["access_token"], time.monotonic()+int(token["expires_in"])-60)
            return _access[0]
        except (GLib.Error, ValueError, KeyError, ImportError):
            raise RuntimeError("Periksa --catalog-login dan keyring") from None


def catalog(mode, query, cancelled=None):
    kind = "playlist" if mode == "playlist" else "track"
    if cancelled and cancelled.is_set():
        return []
    token = access()
    # Only use fixed API paths and validated IDs. Never forward tokens to paging URLs.
    detail = URI.fullmatch(query[1:]) if query.startswith(">") else None
    if detail and detail[1] != "track":
        resource = {"artist": "albums", "album": "tracks", "playlist": "items"}[detail[1]]
        path = f"{detail[1]}s/{detail[2]}/{resource}"
    elif query:
        for prefix in ("album", "artist", "playlist"):
            if query.startswith(prefix + ":"):
                kind, query = prefix, query.split(":", 1)[1].strip()
                break
        path = "search"
    else:
        path = "me/playlists"

    rows = []
    limit = 10 if path.endswith("/albums") else 50
    for offset in range(0, 500, limit):
        if cancelled and cancelled.is_set():
            return []
        if path == "search":
            fields = urlencode(dict(q=query, type=kind, limit=10))
            page = request(API+"search?"+fields, access=token)[kind+"s"]
        else:
            page = request(API+path+f"?limit={limit}&offset={offset}", access=token)
        for item in page["items"][:limit]:
            if path.endswith("/items") and item:
                item = item.get("item") or item.get("track")
            if not item or not URI.fullmatch(item.get("uri") or ""):
                continue
            artists = ", ".join(a["name"] for a in item.get("artists", []))
            rows.append(Choice(item["name"], artists or item.get("type", kind).title(), item["uri"]))
        if path == "search" or not page.get("next"):
            break
    return rows
