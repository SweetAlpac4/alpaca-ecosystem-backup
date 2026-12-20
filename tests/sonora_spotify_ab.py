#!/usr/bin/python3
"""Opt-in comparison using existing Sonora Flatpak pairing and a private null sink.

This changes playback and allows Soloist and the read-only catalog to refresh
their sessions normally. Run only after all pre-existing Soloist sessions exit.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import tempfile
import time

import sonora_perf as perf

EXTRA = ("soloist",)
SINK = "sonora_ab"
APPLETS = {"sonora", "soloist"}
APP_ID = "io.github.nolight132.sonora"


def require_clear():
    for entry in Path("/proc").glob("[0-9]*/comm"):
        try:
            if entry.stat().st_uid == os.getuid() and entry.read_text().strip() in APPLETS:
                raise RuntimeError("Close existing Sonora and Soloist sessions before the live test")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue


class IPC:
    def __init__(self, sock):
        self.sock = sock
        self.pending = bytearray()
        self.state = None
        self.lyrics = None
        self.wave = False
        self.replies = {}
        self.sequence = 0

    def send(self, *args):
        self.sock.sendall((json.dumps(args) + "\n").encode())

    def pump(self, timeout):
        if not select.select([self.sock], [], [], timeout)[0]:
            return
        chunk = self.sock.recv(65536)
        if not chunk:
            raise RuntimeError("Sonora IPC disconnected")
        self.pending.extend(chunk)
        while (end := self.pending.find(b"\n")) >= 0:
            kind, *payload = json.loads(self.pending[:end])
            del self.pending[:end + 1]
            if kind == "status":
                self.state = payload
            elif kind == "lyrics":
                self.lyrics = payload[0]
            elif kind == "wave" and max(payload[1], default=0) > .01:
                self.wave = True
            elif kind in ("choices", "play"):
                self.replies[payload[0]] = payload[1:]

    def wait(self, ready, timeout=20):
        deadline = time.monotonic() + timeout
        while not ready():
            left = deadline - time.monotonic()
            if left <= 0:
                raise RuntimeError("Sonora did not reach the requested state")
            self.pump(min(.2, left))

    def request(self, name, *args, timeout=20):
        self.sequence += 1
        key = self.sequence
        self.send(name, key, *args)
        self.wait(lambda: key in self.replies, timeout)
        return self.replies.pop(key)

    def playing(self, track=None):
        return bool(self.state and self.state[2] == "Playing"
                    and (track is None or self.state[4].get("xesam:url") == track))


def service(stack, command, env):
    proc = subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop():
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    stack.callback(stop)


def audio_fixture(stack, root):
    runtime = root / "audio"
    runtime.mkdir(mode=0o700)
    config = root / "audio-config/wireplumber/wireplumber.conf.d"
    config.mkdir(parents=True)
    config.joinpath("10-fixture.conf").write_text("""wireplumber.profiles = {
      main = {
        monitor.alsa = disabled
        monitor.alsa-midi = disabled
        monitor.bluez = disabled
        monitor.bluez-midi = disabled
        monitor.v4l2 = disabled
        monitor.libcamera = disabled
      }
    }""")
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_CONFIG_HOME=str(root/"audio-config"),
               DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(root/"private-no-session-bus"),
               GIO_USE_VFS="local")
    for key in ("PIPEWIRE_RUNTIME_DIR", "PIPEWIRE_REMOTE", "PULSE_SERVER", "PULSE_RUNTIME_PATH"):
        env.pop(key, None)
    for name, endpoint in (("pipewire", "pipewire-0"), ("wireplumber", None),
                           ("pipewire-pulse", "pulse/native")):
        service(stack, [name], env)
        if endpoint:
            perf.until((runtime/endpoint).exists)
    subprocess.run(["pw-cli", "create-node", "adapter",
                    "{ factory.name=support.null-audio-sink node.name=" + SINK +
                    " media.class=Audio/Sink object.linger=true audio.position=[ FL FR ] }"],
                   env=env, check=True, stdout=subprocess.DEVNULL)
    time.sleep(.5)
    return runtime, env


def audio_nodes(env):
    return json.loads(perf.command(["pw-dump", "-N"], env=env, timeout=4))


def playback(env, pid=None):
    for node in audio_nodes(env):
        info = node.get("info") or {}
        props = info.get("props", {})
        if (props.get("media.class") == "Stream/Output/Audio"
                and props.get("application.process.binary") == "soloist"
                and (pid is None or str(props.get("application.process.id")) == str(pid))):
            yield node["id"], info.get("state"), props.get("application.process.id")


def audio_format(env, node):
    raw = perf.command(["pw-top", "-b", "-n", "2"], env=env, timeout=5)
    for row in reversed(raw.splitlines()):
        fields = row.split()
        if len(fields) >= 12 and fields[0] == "R" and fields[1] == str(node):
            return {"quantum": int(fields[2]), "graph_hz": int(fields[3]),
                    "errors": int(fields[8]), "format": fields[9],
                    "channels": int(fields[10]), "sample_hz": int(fields[11])}
    raise RuntimeError("No running Soloist stream format in the private graph")


def capture_pcm(env, node_id, rate):
    node = next(item for item in audio_nodes(env) if item["id"] == node_id)
    serial = node["info"]["props"]["object.serial"]
    properties = ("{ node.dont-fallback=true node.dont-reconnect=true "
                  "node.dont-move=true node.passive=true }")
    size = 4 * rate * 2 * 4
    with subprocess.Popen(
            ["pw-record", "--target", str(serial), "--properties", properties, "--raw",
             "--rate", str(rate), "--channels", "2", "--format", "f32", "--latency", "40ms", "-"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as recorder:
        data = bytearray()
        deadline = time.monotonic() + 10
        try:
            while len(data) < size:
                left = deadline - time.monotonic()
                if left <= 0 or not select.select([recorder.stdout], [], [], left)[0]:
                    raise RuntimeError("Timed out capturing the fixture PCM")
                chunk = os.read(recorder.stdout.fileno(), min(65536, size - len(data)))
                if not chunk:
                    raise RuntimeError("PipeWire capture ended before the PCM window")
                data.extend(chunk)
        finally:
            recorder.terminate()
            try:
                recorder.wait(timeout=2)
            except subprocess.TimeoutExpired:
                recorder.kill()
                recorder.wait()
    return data


def compare_pcm(base, candidate, rate):
    import numpy as np

    a = np.frombuffer(base, dtype="<f4").reshape(-1, 2).astype(float)
    b = np.frombuffer(candidate, dtype="<f4").reshape(-1, 2).astype(float)
    frames = len(a)
    size = 1 << (2 * frames - 1).bit_length()
    ac = a.mean(axis=1)
    bc = b.mean(axis=1)
    corr = np.fft.irfft(np.fft.rfft(ac, size) * np.fft.rfft(bc, size).conjugate(), size)
    max_lag = min(2 * rate, frames // 2)
    lags = np.arange(-max_lag, max_lag + 1)
    lag = int(lags[np.argmax(corr[lags % size])])
    if lag < 0:
        a, b = a[:lag], b[-lag:]
    elif lag > 0:
        a, b = a[lag:], b[:-lag]
    rms_a, rms_b = np.sqrt(np.mean(a*a, axis=0)), np.sqrt(np.mean(b*b, axis=0))
    if not np.all(rms_a > .0001) or not np.all(rms_b > .0001):
        raise RuntimeError("Silence in the aligned PCM comparison")
    return {"sample_hz": rate, "frames_compared": len(a), "lag_frames": lag,
            "pearson": [round(float(np.corrcoef(a[:, i], b[:, i])[0, 1]), 6) for i in range(2)],
            "rms_delta_db": [round(float(x), 5) for x in 20*np.log10(rms_b/rms_a)],
            "peak_abs_difference": round(float(np.max(np.abs(a-b))), 6)}


def trial(args, number, variant, root, audio_root, graph_env, flatpak):
    require_clear()
    path = root / f"r{number}"
    path.mkdir(mode=0o700)
    runtime = path / "r"
    runtime.mkdir(mode=0o700)
    home = path / "h"
    home.mkdir(mode=0o700)
    repo = args.baseline if variant == "baseline" else args.candidate
    subprocess.run([repo/"restore.py", "--home", home, "--only", "sonora"],
                   stdout=subprocess.DEVNULL, check=True)
    private_app = home/".var/app"/APP_ID
    private_app.mkdir(parents=True)
    (private_app/"data").symlink_to(flatpak/"data", target_is_directory=True)
    (private_app/"cache").symlink_to(flatpak/"cache", target_is_directory=True)
    native = variant == "rust"
    env = dict(os.environ, HOME=str(home), XDG_RUNTIME_DIR=str(runtime),
               PIPEWIRE_RUNTIME_DIR=str(audio_root), PULSE_SINK=SINK,
               PULSE_SERVER="unix:"+str(audio_root/"pulse/native"),
               GIO_USE_VFS="local", SONORA_PERFORMANCE="balanced")
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "TMUX", "TMUX_PANE", "PINFETCH_GHOSTTY",
                "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "PIPEWIRE_REMOTE",
                "SONORA_NATIVE_WAVE", "SONORA_REDUCED_MOTION", "SONORA_AUDIO_CACHE_MB",
                "SONORA_AUDIO_CACHE_DIR"):
        env.pop(key, None)
    if native:
        env["SONORA_NATIVE_WAVE"] = str(args.native)
    config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"alpaca-sonora/lyrics"
    if config.is_file() and config.read_bytes()[:16].strip() == b"lrclib":
        prefs = home/".config/alpaca-sonora"
        prefs.mkdir(exist_ok=True)
        (prefs/"lyrics").write_text("lrclib\n")
    mux = ["tmux", "-S", str(runtime/"tm"), "-f", "/dev/null"]
    endpoint = runtime / f"pinfetch-{os.getuid()}/sonora.sock"

    def tmux(*cmd):
        return perf.command([*mux, *cmd], env=env, stderr=subprocess.DEVNULL, timeout=5)

    def samples():
        return perf.sample(runtime, EXTRA)

    def primary():
        matches = {p for p, row in samples().items() if row["component"] == "soloist"}
        return next((p for _, _, pid in playback(graph_env) if (p := int(pid)) in matches), None)

    def ready(ipc):
        return ipc.state and ipc.state[1].startswith("Spasi untuk")

    def route():
        return next((node for node, state, _ in playback(graph_env) if state == "running"), None)

    result = {"variant": variant, "trial": number}
    start = time.monotonic()
    try:
        tmux("new-session", "-d", "-x", "47", "-y", "28", str(home/".local/bin/spotify-panel"),
             "--spotify-sonora")
        perf.until(endpoint.exists)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.connect(str(endpoint))
            ipc = IPC(sock)
            ipc.wait(lambda: ready(ipc))
            result["ready_ms"] = round((time.monotonic() - start)*1000, 1)
            if ipc.playing():
                ipc.send("control", "PlayPause")
                ipc.wait(lambda: ipc.state[2] != "Playing")
            result["idle"] = perf.observe(runtime, args.seconds, extra=EXTRA)
            started = time.monotonic()
            tmux("send-keys", "Space")
            ipc.wait(ipc.playing)
            perf.until(route, timeout=15)
            result["activation_ms"] = round((time.monotonic() - started)*1000, 1)
            error, _ = ipc.request("play", {"title": "Fixture", "subtitle": "", "link": args.track})
            if error:
                raise RuntimeError("Soloist rejected the selected fixture track")
            ipc.wait(lambda: ipc.playing(args.track))
            perf.until(route)
            time.sleep(1)
            node = route()
            result["format_before"] = audio_format(graph_env, node)
            if args.pcm:
                rate = result["format_before"]["sample_hz"]
                args.captures[variant] = (rate, capture_pcm(graph_env, node, rate))
            phases = {"lyrics": (False, None), "spectrum": (True, "sonora-wave" if native else "pw-record")}
            for name, (use_wave, component) in phases.items():
                def verify(processes):
                    ipc.pump(0)
                    counts = Counter(p["component"] for p in processes.values())
                    if not ipc.playing(args.track) or counts["sonora_daemon.py"] != 1 or not counts["soloist"]:
                        raise RuntimeError("Playback did not remain on the fixture during sampling")
                    if component and (counts[component] != 1 or counts[
                            "pw-record" if native else "sonora-wave"]):
                        raise RuntimeError("Wrong visualizer helper appeared during sampling")
                    if not component and (counts["pw-record"] or counts["sonora-wave"]):
                        raise RuntimeError("Capture helper appeared with visualizer disabled")

                if use_wave:
                    start = time.monotonic()
                    tmux("send-keys", "v")
                    # Also verifies usable nonzero spectrum over the daemon socket.
                    ipc.send("wave", 14)
                    ipc.wait(lambda: ipc.wave)
                    result["first_wave_ms"] = round((time.monotonic() - start)*1000, 1)
                    ipc.send("wave", 0)
                else:
                    ipc.send("lyrics", True)
                result[name] = perf.observe(runtime, args.seconds, extra=EXTRA, verify=verify)
                if use_wave:
                    if args.soak_seconds:
                        next_graph = time.monotonic()
                        graph_checks = 0

                        def verify_soak(group):
                            nonlocal next_graph, graph_checks
                            verify(group)
                            now = time.monotonic()
                            if now >= next_graph:
                                outputs = list(playback(graph_env))
                                if len(outputs) != 1 or outputs[0][:2] != (node, "running"):
                                    raise RuntimeError("Soloist stream changed during the soak")
                                graph_checks += 1
                                next_graph = now + 10

                        result["soak"] = perf.observe(runtime, args.soak_seconds, extra=EXTRA,
                                                      verify=verify_soak)
                        result["soak_graph_checks"] = graph_checks
                    result["format_after"] = audio_format(graph_env, node)
            result["lyrics_lines"] = len((ipc.lyrics or {}).get("lines", []))
            for name, mode, query in (("search", "song", args.query), ("playlists", "playlist", "")):
                error, items = ipc.request("choices", mode, query, timeout=32)
                result[name] = {"ok": not bool(error), "items": len(items or []),
                                "error": error or None}
            if args.playlist_contents and items and not error:
                for item in items[:3]:
                    if not item["link"].startswith("spotify:playlist:"):
                        continue
                    error, tracks = ipc.request("choices", "song", ">" + item["link"], timeout=32)
                    result["playlist_contents"] = {"ok": not bool(error),
                                                   "items": len(tracks or []), "error": error or None}
                    if tracks:
                        break
            tmux("send-keys", "l")
            ipc.send("control", "PlayPause")
            ipc.wait(lambda: ipc.state[2] == "Paused")
            result["paused"] = perf.observe(runtime, args.seconds, extra=EXTRA)
            if number in (1, 2):
                ipc.send("control", "PlayPause")
                ipc.wait(ipc.playing)
                perf.until(route)
                pid = primary()
                if not pid:
                    raise RuntimeError("Cannot identify the trial's Soloist main process")
                previous = samples()
                os.kill(pid, signal.SIGTERM)
                try:
                    perf.until(lambda: not Path(f"/proc/{pid}").exists(), timeout=15)
                    ipc.wait(lambda: ready(ipc) and any(
                        n not in previous and row["component"] == "soloist"
                        for n, row in samples().items()), timeout=20)
                    ipc.send("control", "PlayPause")
                    ipc.wait(ipc.playing)
                    perf.until(route)
                    result["reconnect"] = True
                except (OSError, RuntimeError) as error:
                    result["reconnect"] = False
                    print(f"{variant} reconnect: {error}", file=sys.stderr)
        cleanup_start = time.monotonic()
        tmux("send-keys", "q")

        def survivors():
            return Counter(row["component"] for row in samples().values() if row["component"] != "tmux")

        try:
            perf.until(lambda: not endpoint.exists() and not survivors() and not list(playback(graph_env)),
                       timeout=6)
        except RuntimeError:
            result["automatic_cleanup"] = False
            result["cleanup_survivors"] = dict(survivors())
        else:
            result["automatic_cleanup"] = True
            result["cleanup_ms"] = round((time.monotonic() - cleanup_start)*1000, 1)
    finally:
        subprocess.run([*mux, "kill-server"], env=env, stderr=subprocess.DEVNULL, check=False)
        # Only processes that inherited the private runtime can be cleaned here.
        for pid, item in samples().items():
            if item["component"] in ("sonora_daemon.py", "soloist", "sonora-wave", "pw-record"):
                try:
                    fd = os.pidfd_open(pid)
                    try:
                        if pid in samples():
                            signal.pidfd_send_signal(fd, signal.SIGTERM)
                    finally:
                        os.close(fd)
                except ProcessLookupError:
                    pass
        perf.until(lambda: not samples() and not endpoint.exists() and not list(playback(graph_env)), timeout=10)
    return result


def main(args):
    if not re.fullmatch(r"spotify:track:[A-Za-z0-9]{22}", args.track):
        raise SystemExit("Provide a valid fixture Spotify track URI")
    flatpak = Path.home()/".var/app"/APP_ID
    if not flatpak.joinpath("data/sonora/soloist/soloist").is_file():
        raise SystemExit("The paired Flatpak Soloist binary does not exist")
    require_clear()
    with tempfile.TemporaryDirectory(prefix="sab-") as scratch, ExitStack() as stack:
        root = Path(scratch)
        audio_root, graph_env = audio_fixture(stack, root)
        args.captures = {}
        for number, variant in enumerate(args.order, 1):
            try:
                print(json.dumps(trial(args, number, variant, root, audio_root, graph_env, flatpak)), flush=True)
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                print(f"{variant} trial {number}: {exc}", file=sys.stderr)
                raise SystemExit(1) from None
        if args.pcm:
            (base_rate, baseline), (rust_rate, rust) = (args.captures[key] for key in ("baseline", "rust"))
            if base_rate != rust_rate:
                raise SystemExit("Mismatched PCM rates")
            print(json.dumps({"pcm_comparison": compare_pcm(baseline, rust, base_rate)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "candidate", "native"):
        parser.add_argument("--"+field, type=lambda p: Path(p).resolve(strict=True), required=True)
    parser.add_argument("--seconds", type=int, default=8)
    parser.add_argument("--soak-seconds", type=int, default=0)
    parser.add_argument("--playlist-contents", action="store_true")
    parser.add_argument("--pcm", action="store_true", help="compare aligned stereo PCM in memory (one trial per variant)")
    parser.add_argument("--track", default="spotify:track:7qiZfU4dY1lWllzX7mPBI3")
    parser.add_argument("--query", default="Shape of You")
    parser.add_argument("--order", nargs="+", choices=("baseline", "rust"),
                        default=["baseline", "rust", "rust", "baseline", "baseline", "rust"])
    options = parser.parse_args()
    if options.seconds < 3:
        parser.error("--seconds must be at least 3")
    if options.soak_seconds < 0:
        parser.error("--soak-seconds cannot be negative")
    if options.pcm and sorted(options.order) != ["baseline", "rust"]:
        parser.error("--pcm requires exactly one trial per variant")
    main(options)
