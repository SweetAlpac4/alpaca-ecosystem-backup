"""A live frequency spectrum from Sonora's PipeWire playback stream."""

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

RATE = 16000
FRAMES = 2048
FRAME_BYTES = 4  # signed 16-bit stereo


def _sonora_serial(local=False, spotify_pid=None):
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
        matches = soloist or binary == "sonora" or app == "sonora" or name == "sonora"
        if local:
            matches = app == "alpaca sonora" and str(props.get("application.process.id")) == str(os.getpid())
        if spotify_pid:
            matches = binary == "soloist" and str(props.get("application.process.id")) == str(spotify_pid)
        if matches:
            serial = int(props.get("object.serial", 0))
            if serial > 0:
                return serial
    return None


class Wave:
    def __init__(self):
        self.local = False
        self.spotify_pid = None
        self._switch_until = 0
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._lookup = None
        self._reader = None
        self._retry_at = 0
        self._pending = bytearray()
        self._window = None
        self._bands = {}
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
        self._bands = {}
        self._last_frame = 0

    def stream_changed(self):
        """A new playbin URI replaces the old PipeWire node, even on repeat."""
        self.stop()
        now = time.monotonic()
        self._retry_at = now + .1
        self._switch_until = now + 1

    def close(self):
        self.stop()
        self._executor.shutdown(cancel_futures=True)

    def _connect(self, now):
        if self._lookup is None:
            self._lookup = self._executor.submit(_sonora_serial, self.local, self.spotify_pid)
        if not self._lookup.done():
            return
        serial = self._lookup.result()
        self._lookup = None
        if serial is None:
            self._retry_at = now + (.2 if self.local and now < self._switch_until else 3)
            return

        # Fail closed if Sonora disappears between discovery and linking.
        props = {"node.dont-fallback": True, "node.dont-reconnect": True,
                 "node.dont-move": True, "node.passive": True}
        guard = ["/usr/bin/setpriv", "--pdeathsig", "TERM"] if self.spotify_pid else []
        self._reader = subprocess.Popen(
            [*guard, "pw-record", "--target", str(serial), "--properties", json.dumps(props),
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

    def _spectrum(self, widths, now):
        # Load NumPy only for tabs that actually display the spectrum.
        import numpy as np

        if self._window is None:
            self._window = np.hanning(FRAMES)[:, None] / (32768 * FRAMES / 2)
            self._input = np.empty((FRAMES, 2))
            self._magnitudes = np.empty((FRAMES // 2 + 1, 2))
            self._cumulative = np.empty(FRAMES // 2 + 1)
        # Sum power from both channels so out-of-phase stereo stays visible.
        frames = np.frombuffer(self._pending, dtype="<i2", count=FRAMES * 2).reshape(-1, 2)
        np.multiply(frames, self._window, out=self._input)
        fft = np.fft.rfft(self._input, axis=0)
        mags = np.abs(fft, out=self._magnitudes)
        np.square(mags, out=mags)
        cumulative = np.add(mags[:, 0], mags[:, 1], out=self._cumulative)
        np.cumsum(cumulative, out=cumulative)
        dt = min(0.2, now - self._last_frame)
        self._last_frame = now
        for old in self._bands.keys() - widths:
            del self._bands[old]
        return {width: self._levels(width, cumulative, dt) for width in widths}

    def _levels(self, width, cumulative, dt):
        import numpy as np
        if width not in self._bands:
            edges = np.geomspace(45, 7800, width + 1)
            bins = np.rint(edges * FRAMES / RATE).astype(int)
            tilt = 2.5 * np.log2(edges[:-1] / 300)
            self._bands[width] = bins, tilt, np.zeros(width), -40
        bins, tilt, levels, peak = self._bands[width]
        db = 10 * np.log10(np.diff(cumulative[bins]) + 1e-12) + tilt
        peak = max(-40, db.max(), peak - 10 * dt)
        target = np.clip((db - peak + 34) / 36, 0, 1)
        rate = np.where(target > levels, 0.028, 0.16)
        levels += (target - levels) * (1 - np.exp(-dt / rate))
        self._bands[width] = bins, tilt, levels, peak
        return levels.tolist()

    def sample(self, widths):
        now = time.monotonic()
        if not widths or now < self._retry_at:
            return {}
        try:
            if self._reader is None:
                self._connect(now)
                return {}
            self._read(now)
        except (OSError, ValueError, subprocess.SubprocessError):
            self.stop()
            self._retry_at = now + 3
            return {}
        if len(self._pending) < FRAMES * FRAME_BYTES:
            return {}
        return self._spectrum(widths, now)
