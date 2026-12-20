"""A live frequency spectrum from Sonora's PipeWire playback stream."""

import json
import math
import os
from pathlib import Path
import socket
import struct
import sys
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from sonora_ipc import config_value

RATE = 16000
FRAMES = 2048
FRAME_BYTES = 4  # signed 16-bit stereo
PARENT_DEATH = ("/usr/bin/setpriv", "--pdeathsig", "TERM")
CUMULATIVE = struct.Struct(f"<{FRAMES // 2 + 1}d")


class NativeWave:
    """Pull one already captured window from an optional local worker."""

    def __init__(self, binary):
        self.binary = binary
        self.process = self.control = None
        self.packet = bytearray(CUMULATIVE.size)
        self.cumulative = memoryview(self.packet).cast("d") if sys.byteorder == "little" else None
        self.bands = {}
        self.current = {}
        self.stamp = self.deadline = 0

    def close(self):
        if self.control:
            self.control.close()
            self.control = None
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            self.process = None
        self.bands.clear()
        self.current.clear()
        self.stamp = 0

    def sample(self, widths, now, local, spotify_pid):
        if self.process is None:
            target = (["spotify", str(spotify_pid)] if spotify_pid else
                      ["local", str(os.getpid())] if local else ["desktop"])
            control, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            self.control = control
            with child:
                self.process = subprocess.Popen(
                    [*PARENT_DEATH, self.binary, *target],
                    stdin=child, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            control.setblocking(False)
            self.deadline = now + 2
        received = False
        try:
            while True:
                size = self.control.recv_into(self.packet)
                if not size:
                    raise EOFError("visualizer stopped")
                if size != CUMULATIVE.size:
                    raise ValueError("invalid visualizer packet")
                received = True
        except BlockingIOError:
            pass
        try:
            self.control.send(b"W")
        except BlockingIOError:
            pass
        if not received:
            if now >= self.deadline:
                raise TimeoutError("visualizer produced no audio")
            return self.current
        cumulative = self.cumulative if self.cumulative is not None else CUMULATIVE.unpack(self.packet)
        self.deadline = now + 2
        dt = min(.2, now - self.stamp)
        self.stamp = now
        for width in self.bands.keys() - widths:
            del self.bands[width]
        self.current = {width: self.levels(width, cumulative, dt) for width in widths}
        return self.current

    def levels(self, width, cumulative, dt):
        if width not in self.bands:
            edges = [45 * (7800 / 45) ** (i / width) for i in range(width + 1)]
            bins = [round(edge * FRAMES / RATE) for edge in edges]
            tilt = [2.5 * math.log2(edge / 300) for edge in edges[:-1]]
            self.bands[width] = bins, tilt, [0.0] * width, -40
        bins, tilt, levels, peak = self.bands[width]
        db = [10 * math.log10(max(0, cumulative[b] - cumulative[a]) + 1e-12) + slope
              for a, b, slope in zip(bins, bins[1:], tilt)]
        peak = max(-40, max(db), peak - 10 * dt)
        attack, decay = 1 - math.exp(-dt / .028), 1 - math.exp(-dt / .16)
        for i, value in enumerate(db):
            target = min(1, max(0, (value - peak + 34) / 36))
            levels[i] += (target - levels[i]) * (attack if target > levels[i] else decay)
        self.bands[width] = bins, tilt, levels, peak
        return levels



def playback_nodes(nodes, local_pid=None, spotify_pid=None):
    for node in nodes:
        if node.get("type") != "PipeWire:Interface:Node":
            continue
        info = node.get("info") or {}
        props = info.get("props", {})
        if props.get("media.class") != "Stream/Output/Audio":
            continue
        binary = props.get("application.process.binary", "").casefold()
        app = props.get("application.name", "").casefold()
        name = props.get("node.name", "").casefold()
        soloist = (binary, app, name) == ("soloist", "spotify", "spotify")
        pid = str(props.get("application.process.id"))
        if local_pid:
            matches = app == "alpaca sonora" and pid == str(local_pid)
        elif spotify_pid:
            matches = binary == "soloist" and pid == str(spotify_pid)
        else:
            matches = soloist or "sonora" in (binary, app, name)
        if matches:
            yield node


def _sonora_serial(local=False, spotify_pid=None):
    result = subprocess.run([*PARENT_DEATH, "pw-dump", "-N"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=2, check=True)
    nodes = playback_nodes(json.loads(result.stdout), os.getpid() if local else None, spotify_pid)
    for node in nodes:
        if node["info"].get("state") == "running":
            serial = int(node["info"]["props"].get("object.serial", 0))
            if serial > 0:
                return serial
    return None


class Wave:
    def __init__(self):
        binary = os.getenv("SONORA_NATIVE_WAVE") or config_value("native-wave", 4096)
        self.native = NativeWave(str(Path(binary).expanduser())) if binary else None
        self.native_failed = False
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
        if self.native:
            self.native.close()
        self.native_failed = False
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
        self._reader = subprocess.Popen(
            [*PARENT_DEATH, "pw-record", "--target", str(serial), "--properties", json.dumps(props),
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
        if self.native and not self.native_failed:
            try:
                return self.native.sample(widths, now, self.local, self.spotify_pid)
            except (EOFError, OSError, ValueError, subprocess.SubprocessError):
                self.native.close()
                self.native_failed = True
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
