"""A live frequency spectrum from Sonora's PipeWire playback stream."""

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

RATE = 16000
FRAMES = 2048
FRAME_BYTES = 4  # signed 16-bit stereo


def _sonora_serial():
    result = subprocess.run(["pw-dump", "-N"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=2, check=True)
    for node in json.loads(result.stdout):
        if node.get("type") != "PipeWire:Interface:Node":
            continue
        info = node.get("info") or {}
        props = info.get("props", {})
        if props.get("media.class") != "Stream/Output/Audio" or info.get("state") != "running":
            continue
        binary = props.get("application.process.binary", "").casefold()
        app = props.get("application.name", "").casefold()
        name = props.get("node.name", "").casefold()
        soloist = (binary, app, name) == ("soloist", "spotify", "spotify")
        if soloist or binary == "sonora" or app == "sonora" or name == "sonora":
            serial = int(props.get("object.serial", 0))
            if serial > 0:
                return serial
    return None


class Wave:
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._lookup = None
        self._reader = None
        self._retry_at = 0
        self._pending = bytearray()
        self._window = None
        self._levels = []
        self._peak = -40
        self._last_frame = 0

    def stop(self):
        if self._lookup is not None:
            self._lookup.cancel()
            self._lookup = None
        if self._reader is not None:
            self._reader.kill()
            self._reader.stdout.close()
            self._reader.wait()
            self._reader = None
        self._retry_at = 0
        self._pending.clear()
        self._levels = []
        self._peak = -40
        self._last_frame = 0

    def _connect(self, now):
        if self._lookup is None:
            self._lookup = self._executor.submit(_sonora_serial)
        if not self._lookup.done():
            return
        serial = self._lookup.result()
        self._lookup = None
        if serial is None:
            self._retry_at = now + 3
            return

        # Fail closed if Sonora disappears between discovery and linking.
        props = {"node.dont-fallback": True, "node.dont-reconnect": True,
                 "node.dont-move": True, "node.passive": True}
        self._reader = subprocess.Popen(
            ["pw-record", "--target", str(serial), "--properties", json.dumps(props),
             "--raw", "--format", "s16", "--rate", str(RATE), "--channels", "2",
             "--latency", "40ms", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
        )
        os.set_blocking(self._reader.stdout.fileno(), False)
        self._last_data = now

    def _read(self, now):
        data = self._reader.stdout.read(65536)
        if data == b"" or (data is None and now - self._last_data > 2):
            self.stop()
            self._retry_at = now + 1
            return
        if not data:
            return
        self._last_data = now
        self._pending.extend(data)
        end = len(self._pending) // FRAME_BYTES * FRAME_BYTES
        del self._pending[:max(0, end - FRAMES * FRAME_BYTES)]

    def _spectrum(self, width, now):
        # Load NumPy only for tabs that actually display the spectrum.
        import numpy as np

        if self._window is None:
            self._window = np.hanning(FRAMES)[:, None] / (32768 * FRAMES / 2)
        if len(self._levels) != width:
            self._levels = np.zeros(width)
            edges = np.geomspace(45, 7800, width + 1)
            self._bins = np.rint(edges * FRAMES / RATE).astype(int)
            self._tilt = 2.5 * np.log2(edges[:-1] / 300)

        # Sum power from both channels so out-of-phase stereo stays visible.
        frames = np.frombuffer(self._pending, dtype="<i2", count=FRAMES * 2).reshape(-1, 2)
        fft = np.fft.rfft(frames * self._window, axis=0)
        power = np.sum(np.abs(fft) ** 2, axis=1)
        bands = np.diff(np.cumsum(power)[self._bins])
        db = 10 * np.log10(bands + 1e-12) + self._tilt

        # Follow changes in loudness, with a fast attack and gentler release.
        dt = min(0.2, now - self._last_frame)
        self._last_frame = now
        self._peak = max(-40, db.max(), self._peak - 10 * dt)
        target = np.clip((db - self._peak + 34) / 36, 0, 1)
        rate = np.where(target > self._levels, 0.028, 0.16)
        self._levels += (target - self._levels) * (1 - np.exp(-dt / rate))
        return self._levels.tolist()

    def sample(self, width: int) -> list[float]:
        now = time.monotonic()
        if width <= 0 or now < self._retry_at:
            return []
        try:
            if self._reader is None:
                self._connect(now)
                return []
            self._read(now)
        except (OSError, ValueError, subprocess.SubprocessError):
            self.stop()
            self._retry_at = now + 3
            return []
        if len(self._pending) < FRAMES * FRAME_BYTES:
            return []
        return self._spectrum(width, now)
