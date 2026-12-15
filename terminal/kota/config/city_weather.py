"""Optional Open-Meteo weather for the idle city. Never wait on the render loop."""

import fcntl
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import os
from pathlib import Path
import tempfile
import threading
import time


REFRESH = 15 * 60
BACKOFF = 5 * 60
MAX_AGE = 2 * 60 * 60

# WMO interpretation codes from https://open-meteo.com/en/docs
CONDITIONS = {
    "cerah": (0, 1),
    "berawan": (2, 3),
    "kabut": (45, 48),
    "gerimis": (51, 53, 55, 56, 57),
    "hujan": (61, 63, 65, 66, 67, 80, 81, 82),
    "salju": (71, 73, 75, 77, 85, 86),
    "badai": (95, 96, 97, 99),
}


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def coordinates(config):
    city = config.get("city")
    lat, lon = config.get("latitude"), config.get("longitude")
    if (isinstance(city, str) and city.strip()
            and type(lat) in (int, float) and -90 <= lat <= 90
            and type(lon) in (int, float) and -180 <= lon <= 180):
        return f"latitude={lat:.2f}&longitude={lon:.2f}"
    return None


def fetch(coords):
    connection = HTTPSConnection("api.open-meteo.com", timeout=4)
    try:
        connection.request("GET", f"/v1/forecast?{coords}&current=weather_code")
        response = connection.getresponse()
        if response.status != 200:
            raise HTTPException(response.status)
        code = json.loads(response.read(65536))["current"]["weather_code"]
        for kind, codes in CONDITIONS.items():
            if type(code) in (int, float) and code in codes:
                return kind
        raise ValueError("Invalid weather code")
    finally:
        connection.close()


class Weather:
    def __init__(self):
        base = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.config = base / "pinfetch" / "cuaca.json"
        self.cache = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "pinfetch"
        self._city = None
        self._snapshot = None, 0
        self._next = 0
        self._busy = threading.Lock()

    def current(self):
        """Poll from each frame. Even the config and cache reads run off-thread."""
        if time.monotonic() >= self._next and self._busy.acquire(blocking=False):
            self._next = time.monotonic() + 30
            try:
                threading.Thread(target=self._refresh, daemon=True).start()
            except RuntimeError:
                self._busy.release()
        return self._snapshot[0]

    def _refresh(self):
        try:
            config = read_json(self.config)
            coords = coordinates(config)
            if not coords:
                self._city = None
                self._snapshot = None, 0
                return
            self._city = config["city"].strip()
            key = hashlib.sha256(coords.encode()).hexdigest()[:16]
            path = self.cache / f"cuaca-{key}.json"
            self.cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.with_suffix(".lock").open("a") as lock:
                # Only the worker waits. Recheck the cache after another tab finishes.
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = read_json(path)
                now = time.time()
                kind, updated = data.get("kind"), data.get("updated")
                if (not isinstance(kind, str) or kind not in CONDITIONS
                        or type(updated) not in (int, float) or not now - MAX_AGE < updated <= now):
                    kind, updated = None, 0
                self._snapshot = kind, updated
                retry = data.get("retry")
                if type(retry) in (int, float) and now < retry <= now + REFRESH:
                    self._next = min(self._next, time.monotonic() + retry - now)
                    return
                try:
                    kind = fetch(coords)
                    updated = time.time()
                    self._snapshot = kind, updated
                    retry = updated + REFRESH
                except (OSError, HTTPException, ValueError, TypeError, KeyError, RecursionError):
                    retry = time.time() + BACKOFF
                with tempfile.NamedTemporaryFile(mode="w", dir=self.cache, delete=False) as temp:
                    json.dump(dict(kind=kind, updated=updated, retry=retry), temp)
                os.replace(temp.name, path)
        except OSError:
            self._snapshot = None, 0
        finally:
            self._busy.release()

    def status(self, timeout=5):
        """Only the explicit status command waits for a network lookup."""
        self.current()
        if self._busy.acquire(timeout=timeout):
            self._busy.release()
        if not self._city:
            return "Lokasi belum diatur. Cuaca lokal nonaktif."
        city = "".join(c for c in self._city if c.isprintable())
        kind, updated = self._snapshot
        source = "Open-Meteo (https://open-meteo.com/)"
        if not kind:
            return f"{city} · Data cuaca belum tersedia · {source}"
        stamp = time.strftime("%H.%M", time.localtime(updated))
        label = "data tersimpan" if time.time() - updated >= REFRESH else "diperbarui"
        return f"{city} · {kind} · {label} {stamp} · {source}"


if __name__ == "__main__":
    print(Weather().status())
