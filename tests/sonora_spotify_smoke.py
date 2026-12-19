"""Opt-in Linux account test. Plays the paired account on a named virtual Pulse sink.

Run after installing this branch. No credentials, metadata, addresses, or audio
samples are printed. The account's playback position and history can change.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time


def wait_until(test, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if test():
            return
        time.sleep(.08)
    raise RuntimeError("Timed out waiting for playback or cleanup")


def nodes():
    for node in json.loads(subprocess.check_output(["pw-dump", "-N"])):
        info = node.get("info") or {}
        yield info.get("props", {}), info.get("state")


def processes(runtime):
    result = {}
    for path in Path("/proc").glob("[0-9]*"):
        try:
            if path.stat().st_uid != os.getuid():
                continue
            name = (path/"comm").read_text().strip()
            if name not in ("soloist", "sonora", "spotify-panel", "python3", "pw-record"):
                continue
            if name not in ("sonora", "soloist"):
                env = (path/"environ").read_bytes().split(b"\0")
                if b"XDG_RUNTIME_DIR=" + bytes(runtime) not in env:
                    continue
                if name == "python3":
                    name = Path(os.fsdecode((path/"cmdline").read_bytes().split(b"\0")[1])).name
            mem = {line.split(":")[0]: int(line.split()[1])
                   for line in (path/"smaps_rollup").read_text().splitlines()[1:]}
            result[path.name] = (name, mem["Pss"], mem["Private_Clean"]+mem["Private_Dirty"],
                                 mem["SwapPss"], mem["Rss"], mem["Pss_Shmem"])
        except (OSError, KeyError, ValueError, IndexError):
            continue
    return result


def verify_signal(endpoint):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(4)
        client.connect(str(endpoint))
        client.sendall(b'["wave",20]\n')
        deadline = time.monotonic() + 8
        with client.makefile("rb") as stream:
            while time.monotonic() < deadline:
                message = json.loads(stream.readline(4 << 20))
                if message[0] == "wave" and max(message[2], default=0) > .01:
                    return
    raise RuntimeError("No nonzero spectrum frame received")


def run(runtime, profile, sink):
    endpoint = runtime / f"pinfetch-{os.getuid()}/sonora.sock"
    old = os.environ["XDG_RUNTIME_DIR"]
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), PIPEWIRE_RUNTIME_DIR=old,
               PULSE_SERVER="unix:"+old+"/pulse/native", PULSE_SINK=sink)
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "TMUX", "TMUX_PANE", "PINFETCH_GHOSTTY"):
        env.pop(key, None)

    def tmux(*args):
        return subprocess.check_output(["tmux", "-S", str(runtime/"tm"), "-f", "/dev/null",
                                        *args], env=env, text=True)

    def audio():
        return [str(p.get("application.process.id")) for p, state in nodes()
                if p.get("media.class") == "Stream/Output/Audio" and state == "running"
                and p.get("application.process.binary") == "soloist" and p.get("target.object") == sink]

    if processes(runtime):
        raise SystemExit("Close Sonora desktop and Soloist before testing")
    if not any(p.get("node.name") == sink and p.get("media.class") == "Audio/Sink"
               and p.get("factory.name") == "support.null-audio-sink" for p, _ in nodes()):
        raise SystemExit("Expected the named PipeWire null sink")
    start = time.monotonic()
    try:
        tmux("new-session", "-d", "-x", "47", "-y", "28", "spotify-panel", profile)
        wait_until(lambda: "Spasi untuk" in tmux("capture-pane", "-p"))
        ready = time.monotonic()
        tmux("send-keys", "Space")
        wait_until(audio)
        playing = time.monotonic()
        tmux("send-keys", "v")
        verify_signal(endpoint)
        tmux("new-window", "-d", "spotify-panel", profile)
        wait_until(lambda: sum(v[0] == "spotify-panel" for v in processes(runtime).values()) == 2)
        time.sleep(1)
        group, streams = processes(runtime), audio()
        names = [row[0] for row in group.values()]
        if ("sonora" in names or names.count("sonora_daemon.py") != 1 or len(streams) != 1
                or group[streams[0]][0] != "soloist" or names.count("pw-record") != 1):
            raise RuntimeError("Unexpected playback process or stream count")
        print(json.dumps(dict(ready_ms=round(1000*(ready-start)), audio_ms=round(1000*(playing-ready)),
                              processes=len(group), pss_kib=sum(r[1] for r in group.values()),
                              uss_kib=sum(r[2] for r in group.values()), swap_pss_kib=sum(r[3] for r in group.values()),
                              max_rss_kib=max(r[4] for r in group.values()), shmem_pss_kib=sum(r[5] for r in group.values()))))
        tmux("send-keys", "-t", ":0", "Space")
        wait_until(lambda: not audio())
    finally:
        subprocess.run(["tmux", "-S", str(runtime/"tm"), "kill-server"], env=env, stderr=subprocess.DEVNULL)
        wait_until(lambda: not endpoint.exists() and not processes(runtime) and not audio())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("spotify", "spotify-sonora"), required=True)
    parser.add_argument("--sink", required=True)
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="alpaca-check-") as root:
        run(Path(root), "--"+opts.profile, opts.sink)
