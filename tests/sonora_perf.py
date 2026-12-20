#!/usr/bin/python3
"""Benchmark installed Sonora in a private D-Bus/PipeWire session with a null sink."""

import argparse
from array import array
from collections import defaultdict
from contextlib import ExitStack
import json
import math
import os
import select
import shutil
import signal
from pathlib import Path
from statistics import median
import sys
import subprocess
import tempfile
import time
import wave

TICKS = os.sysconf("SC_CLK_TCK")
REPO = Path(__file__).resolve().parents[1]
INFRASTRUCTURE = {"tmux", "ghostty", "Xvfb"}
RESULT_PREFIX = "SONORA_BENCHMARK_RESULT="


def command(args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def until(test, timeout=8):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if test():
            return round((time.monotonic() - start) * 1000, 1)
        time.sleep(.02)
    raise RuntimeError("Timed out waiting for Sonora")


def counters(path):
    return {key: int(value.split()[0]) for line in path.read_text().splitlines()
            for key, _, value in [line.partition(":")] if value.split()
            and value.split()[0].isdigit()}


def sample(runtime, extra=()):
    result = {}
    expected = {"spotify-panel", "sonora_daemon.py", "pw-record", "sonora-wave"} | INFRASTRUCTURE | set(extra)
    marker = os.fsencode("XDG_RUNTIME_DIR=" + str(runtime))
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            argv = (proc / "cmdline").read_bytes().split(b"\0", 3)
            names = [Path(os.fsdecode(arg)).name for arg in argv[:2]]
            name = next((n for n in names if n in expected), "")
            if not name and names[0].startswith("tmux:"):
                name = "tmux"
            if not name or marker not in (proc / "environ").read_bytes().split(b"\0"):
                continue
            stat = (proc / "stat").read_text().rsplit(")", 1)[1].split()
            mem = counters(proc / "smaps_rollup")
            io = counters(proc / "io")
            ctx = 0
            for task in (proc / "task").iterdir():
                try:
                    status = counters(task / "status")
                    ctx += status["voluntary_ctxt_switches"] + status["nonvoluntary_ctxt_switches"]
                except (FileNotFoundError, ProcessLookupError):
                    continue
            result[int(proc.name)] = dict(
                component=name, ticks=int(stat[11]) + int(stat[12]), contexts=ctx,
                rss=mem["Rss"], pss=mem["Pss"], uss=mem["Private_Clean"] + mem["Private_Dirty"],
                swap=mem["SwapPss"], anon=mem.get("Pss_Anon", 0), file=mem.get("Pss_File", 0),
                shmem=mem.get("Pss_Shmem", 0), threads=int(stat[17]),
                fds=len(list((proc / "fd").iterdir())), processes=1,
                read_bytes=io["read_bytes"], write_bytes=io["write_bytes"])
        except (OSError, KeyError, ValueError):
            continue
    return result


def observe(runtime, seconds, action=None, stream=None, *, extra=(), verify=None):
    start = time.monotonic()
    previous = sample(runtime, extra)
    points = defaultdict(list)
    totals = defaultdict(lambda: defaultdict(float))
    last_action = start
    while (now := time.monotonic()) - start < seconds:
        if action and now - last_action >= 5:
            action()
            last_action = now
        time.sleep(min(1, max(0, seconds - (now - start))))
        current = sample(runtime, extra)
        if verify:
            verify(current)
        grouped = defaultdict(lambda: defaultdict(int))
        for pid, row in current.items():
            group = row["component"]
            scopes = (group,) if group in INFRASTRUCTURE else (group, "app")
            for scope in scopes:
                for key, value in row.items():
                    if key == "component":
                        continue
                    if key in {"ticks", "contexts", "read_bytes", "write_bytes"}:
                        if pid in previous:
                            totals[scope][key] += max(0, value - previous[pid][key])
                    else:
                        grouped[scope][key] += value
        for group, data in grouped.items():
            points[group].append(data)
        if stream:
            print(json.dumps({"elapsed_s": round(time.monotonic() - start, 1),
                              "app": grouped["app"], "daemon": grouped["sonora_daemon.py"],
                              "visualizer": {key: grouped[key].get("processes", 0)
                                             for key in ("sonora-wave", "pw-record")}}),
                  file=stream, flush=True)
        previous = current
    elapsed = time.monotonic() - start
    return {group: {**{key: [round(median(row[key] for row in rows), 1),
                             max(row[key] for row in rows)] for key in rows[0]},
                    "cpu_pct": round(totals[group]["ticks"] / TICKS / elapsed * 100, 2),
                    "contexts_s": round(totals[group]["contexts"] / elapsed, 2),
                    "read_bytes": totals[group]["read_bytes"], "write_bytes": totals[group]["write_bytes"],
                    "delta_pss": rows[-1]["pss"] - rows[0]["pss"],
                    "delta_uss": rows[-1]["uss"] - rows[0]["uss"]}
            for group, rows in points.items() if rows and rows[0]}


def playback_fixture(root):
    music = root / "music"
    music.mkdir()
    for name, hz in (("alpha", 440), ("beta", 880)):
        second = array("h")
        for i in range(48000):
            value = int(8192 * math.sin(hz * math.tau * i / 48000))
            second.extend((value, -value))
        with wave.open(str(music / (name + ".wav")), "wb") as out:
            out.setparams((2, 2, 48000, 0, "NONE", ""))
            for _ in range(60):
                out.writeframes(second)
        (music / (name + ".lrc")).write_text(
            "[00:00.00]Fixture lyrics\n[00:03.50]Second line\n", encoding="utf-8")
    return music


def run(args, root):
    runtime = root / "run"
    runtime.mkdir(mode=0o700)
    music = playback_fixture(root)
    config = root / ".config/wireplumber/wireplumber.conf.d"
    config.mkdir(parents=True)
    (config / "10-fixture.conf").write_text("""wireplumber.profiles = {
        main = {
            monitor.alsa = disabled
            monitor.alsa-midi = disabled
            monitor.bluez = disabled
            monitor.bluez-midi = disabled
            monitor.v4l2 = disabled
            monitor.libcamera = disabled
        }
    }""")
    env = dict(os.environ, HOME=str(root), XDG_RUNTIME_DIR=str(runtime), PULSE_SINK="alpaca_fixture",
               GIO_USE_VFS="local", SONORA_PERFORMANCE=args.profile)
    env.pop("SONORA_NATIVE_WAVE", None)
    if args.native:
        env["SONORA_NATIVE_WAVE"] = str(args.native.resolve())
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "TMUX", "TMUX_PANE", "XDG_CONFIG_HOME",
                "XDG_DATA_HOME", "XDG_CACHE_HOME", "PULSE_SERVER", "PIPEWIRE_REMOTE",
                "PIPEWIRE_RUNTIME_DIR", "PULSE_RUNTIME_PATH", "PINFETCH_GHOSTTY"):
        env.pop(key, None)
    modules = ["pinfetch", "sonora"] if args.ghostty else ["sonora"]
    if args.ghostty:
        env["PINFETCH_GHOSTTY"] = "1"
        shutil.copyfile(args.repo / "terminal/sonora/desktop/alpacasonora.png", music / "cover.png")
    subprocess.run([args.repo / "restore.py", "--home", root, "--only", *modules],
                   check=True, stdout=subprocess.DEVNULL)
    panel = str(root / ".local/bin/spotify-panel")
    mux = ["tmux", "-S", str(runtime / "tmux"), "-f", "/dev/null"]

    def tmux(*args):
        return command([*mux, *args], env=env, stderr=subprocess.DEVNULL)

    def visible(text):
        try:
            return text in tmux("capture-pane", "-p", "-t", ":0")
        except subprocess.CalledProcessError:
            return False

    def node_count():
        nodes = json.loads(command(["pw-dump", "-N"], env=env))
        return sum((node.get("info") or {}).get("props", {}).get("application.name")
                   == "Alpaca Sonora" for node in nodes if node["type"].endswith(":Node"))

    def cleanup_panels():
        subprocess.run([*mux, "kill-server"], env=env, stderr=subprocess.DEVNULL)
        for pid, row in sample(runtime).items():
            if row["component"] == "sonora_daemon.py":
                try:
                    os.kill(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        until(lambda: not sample(runtime))

    def visualizer_pid():
        name = "sonora-wave" if args.native else "pw-record"
        return next((pid for pid, row in sample(runtime).items() if row["component"] == name), None)

    result = {}
    with ExitStack() as stack:
        def stop(proc):
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

        for name, socket in (("pipewire", "pipewire-0"), ("wireplumber", None),
                             ("pipewire-pulse", "pulse/native")):
            log = stack.enter_context((root / (name + ".log")).open("w"))
            proc = subprocess.Popen([name], env=env, stdout=log, stderr=log)
            stack.callback(stop, proc)
            if socket:
                until((runtime / socket).exists)
        subprocess.run(["pw-cli", "create-node", "adapter",
                        "{ factory.name=support.null-audio-sink node.name=alpaca_fixture "
                        "media.class=Audio/Sink object.linger=true audio.position=[ FL FR ] }"],
                       env=env, check=True, stdout=subprocess.DEVNULL)
        stack.callback(cleanup_panels)
        time.sleep(.5)
        tmux("new-session", "-d", "-x", "47", "-y", "28", "sleep", "infinity")
        tmux("set-option", "-w", "remain-on-exit", "on")
        if args.ghostty:
            tmux("set-option", "-w", "window-size", "manual")
            tmux("resize-window", "-x", "47", "-y", "28")
            tmux("set-option", "allow-passthrough", "on")
            log = stack.enter_context((root / "renderer.log").open("w"))
            x11 = subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", "1024x768x24",
                                    "-nolisten", "tcp"], env=env, stdout=subprocess.PIPE,
                                   stderr=log, text=True)
            stack.callback(stop, x11)
            if not select.select([x11.stdout], [], [], 8)[0]:
                raise RuntimeError("Xvfb did not create a display")
            with x11.stdout:
                display = x11.stdout.readline().strip()
            if not display.isdecimal():
                raise RuntimeError("Xvfb did not report a display number")
            desktop_env = dict(env, DISPLAY=":" + display, GDK_BACKEND="x11",
                               LIBGL_ALWAYS_SOFTWARE="1", NO_AT_BRIDGE="1")
            start = time.monotonic()
            renderer = subprocess.Popen(
                ["ghostty", "--gtk-single-instance=false", "--config-file=/dev/null",
                 "--window-width=47", "--window-height=29", "-e", *mux, "attach-session"],
                env=desktop_env, stdout=log, stderr=log)
            stack.callback(stop, renderer)
            until(lambda: bool(tmux("list-clients")), timeout=15)
            result["ghostty_ready_ms"] = round((time.monotonic() - start) * 1000, 1)

        def open_panel(*extra):
            start = time.monotonic()
            tmux("respawn-pane", "-k", "-t", ":0", panel, *extra)
            return start

        def ready(start, text):
            until(lambda: visible(text))
            return round((time.monotonic() - start) * 1000, 1)

        def send(*keys):
            tmux("send-keys", "-t", ":0", *keys)

        def phase(name):
            result[name] = observe(runtime, args.seconds)

        endpoint = runtime / f"pinfetch-{os.getuid()}/sonora.sock"
        result["cold_ms"] = ready(open_panel(), "Buka Sonora")
        if not args.endurance:
            phase("offline")
        send("q")
        until(lambda: tmux("display-message", "-p", "-t", ":0", "#{pane_dead}") == "1")
        if not endpoint.exists():
            raise RuntimeError("Warm attach missed the running daemon")
        result["warm_ms"] = ready(open_panel(), "Buka Sonora")
        send("q")
        until(lambda: not endpoint.exists())
        result["local_ready_ms"] = ready(open_panel("--local", str(music), "--keep-playing"), "alpha")
        if not args.endurance:
            phase("local_stopped")
        start = time.monotonic()
        send("Space")
        result["play_to_lyrics_ms"] = ready(start, "Fixture lyrics")
        if not args.endurance:
            phase("lyrics_only")
        if not args.endurance_lyrics:
            start = time.monotonic()
            send("v")
            result["first_spectrum_ms"] = ready(start, "▁▁")
            if not visualizer_pid():
                raise RuntimeError("The requested visualizer did not produce the measured frame")
        if args.endurance:
            target = args.endurance.resolve()
            with target.open("w") as stream:
                key = iter(("Right", "Left") * (args.seconds // 5 + 2))
                result["endurance"] = observe(runtime, args.seconds, lambda: send(next(key)), stream)
        else:
            phase("spectrum")
            if args.audio_graph:
                result["audio_graph"] = command(["pw-top", "-b", "-n", "2"], env=env, timeout=5)
            tmux("new-window", "-d", panel)
            tmux("send-keys", "-t", ":1", "v")
            phase("two_panels")
            tmux("kill-window", "-t", ":1")
            send("l")
            phase("lyrics")
            start = time.monotonic()
            send("Space")
            result["pause_to_text_ms"] = ready(start, "Dijeda")
            phase("paused")
            send("Space")
            until(lambda: visible("Memutar"))
        if args.crash_check:
            if not args.endurance or args.endurance_lyrics:
                send("v")
            until(lambda: visible("▁▁"))
            before = sample(runtime)
            old = next(pid for pid, row in before.items() if row["component"] == "sonora_daemon.py")
            if not (reader := visualizer_pid()):
                raise RuntimeError("No visualizer to verify after the daemon crash")
            os.kill(old, signal.SIGKILL)
            until(lambda: visible("Berhenti"))
            until(lambda: all(not Path(f"/proc/{pid}").exists() for pid in (reader, old)))
            after = sample(runtime)
            if not any(pid != old and row["component"] == "sonora_daemon.py"
                       for pid, row in after.items()):
                raise RuntimeError("TUI failed to reconnect after its daemon crashed")
            send("Space")
            until(lambda: visible("▁▁"))
            result["daemon_crash_recovered"] = True
        send("q")
        time.sleep(1.5)
        if not endpoint.exists() or node_count() != 1:
            raise RuntimeError("Playback did not survive the last panel")
        result["reconnect_ms"] = ready(open_panel(), "Memutar")
        if args.resize_check:
            tmux("resize-window", "-t", ":0", "-x", "18", "-y", "10")
            until(lambda: visible("Perbesar panel"))
            tmux("resize-window", "-t", ":0", "-x", "47", "-y", "28")
            until(lambda: visible("Memutar"))
            result["resize"] = True
        send("Space")
        until(lambda: visible("Dijeda"))
        send("q")
        until(lambda: tmux("display-message", "-p", "-t", ":0", "#{pane_dead}") == "1")
        if tmux("display-message", "-p", "-t", ":0", "#{pane_dead_status}") != "0":
            raise RuntimeError("Panel exited abnormally")
        until(lambda: not endpoint.exists() and not node_count())
        until(lambda: all(row["component"] in INFRASTRUCTURE for row in sample(runtime).values()))
        result["cleanup"] = True
    return result


def launch(args):
    command = ["dbus-run-session"]
    with tempfile.TemporaryDirectory(prefix="sonora-bus-") as directory:
        if args.ghostty:
            # Start a session bus without service activation. Ghostty can draw
            # without reaching the host desktop, keyring or accessibility bus.
            config = Path(directory) / "session.conf"
            config.write_text(f"""<busconfig>
  <type>session</type>
  <listen>unix:tmpdir={directory}</listen>
  <auth>EXTERNAL</auth>
  <policy context="default">
    <allow send_destination="*"/>
    <allow receive_sender="*"/>
    <allow own="*"/>
  </policy>
</busconfig>""")
            command.extend(["--config-file", config])
        command.extend(["--", "/usr/bin/python3", __file__, *sys.argv[1:], "--inside"])
        result = subprocess.run(command, stdout=subprocess.PIPE, text=True)
        for line in result.stdout.splitlines():
            if line.startswith(RESULT_PREFIX):
                print(line.removeprefix(RESULT_PREFIX))
            else:
                print(line, file=sys.stderr)
        return result.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=REPO)
    parser.add_argument("--seconds", type=int, default=5)
    parser.add_argument("--profile", choices=("eco", "balanced", "performance"), default="balanced")
    parser.add_argument("--native", type=Path, help="test this native worker and disallow silent fallback")
    parser.add_argument("--ghostty", action="store_true", help="attach Ghostty to tmux using a private software-rendered X11 display")
    parser.add_argument("--audio-graph", action="store_true", help="sample pw-top during active playback")
    parser.add_argument("--crash-check", action="store_true", help="kill the private daemon and verify reconnection")
    parser.add_argument("--resize-check", action="store_true", help="shrink and restore the pane without keyboard input")
    parser.add_argument("--endurance", type=Path, help="write one JSON record per sample")
    parser.add_argument("--endurance-lyrics", action="store_true", help="isolate playback without starting the visualizer")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.repo = args.repo.resolve()
    if args.seconds < 2:
        parser.error("--seconds requires at least two samples")
    if args.endurance_lyrics and not args.endurance:
        parser.error("--endurance-lyrics requires --endurance")
    if not args.inside:
        raise SystemExit(launch(args))
    with tempfile.TemporaryDirectory(prefix="sonora-perf-") as directory:
        print(RESULT_PREFIX + json.dumps(run(args, Path(directory)), sort_keys=True))
