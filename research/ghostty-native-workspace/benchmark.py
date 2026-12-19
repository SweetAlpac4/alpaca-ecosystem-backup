"""Three-way, three-repeat isolated Ghostty/tmux resource microbenchmark."""
import json
import os
import pathlib
import shlex
import socket
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent
SYSTEM_TMUX = "/usr/bin/tmux"
FIXED_TMUX = str(ROOT / "tmux-fixed-install/bin/tmux")
SECONDS = 30


def smaps(pid):
    values = {}
    try:
        for line in pathlib.Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            fields = line.split()
            if len(fields) >= 2 and fields[0].rstrip(":") in ("Rss", "Pss", "Private_Clean", "Private_Dirty", "SwapPss"):
                values[fields[0].rstrip(":")] = int(fields[1])
        values["USS"] = values.get("Private_Clean", 0) + values.get("Private_Dirty", 0)
        status = pathlib.Path(f"/proc/{pid}/status").read_text().splitlines()
        values["Threads"] = int(next(x.split()[1] for x in status if x.startswith("Threads:")))
        stat = pathlib.Path(f"/proc/{pid}/stat").read_text().split()
        values["CPU_ticks"] = int(stat[13]) + int(stat[14])
        return values
    except (OSError, StopIteration, ValueError, IndexError):
        return None


def peer_pid(path):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(str(path))
        import struct
        return struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]
    finally:
        sock.close()


def descendants(pid):
    found = set()
    todo = [pid]
    while todo:
        current = todo.pop()
        try:
            children = pathlib.Path(f"/proc/{current}/task/{current}/children").read_text().split()
        except OSError:
            continue
        for child in map(int, children):
            if child not in found:
                found.add(child)
                todo.append(child)
    return found


def run_one(name, repeat):
    with tempfile.TemporaryDirectory(prefix=f"alpaca-{name}-{repeat}-", dir=ROOT) as td:
        work = pathlib.Path(td)
        home = work / "home"
        (home / ".config/ghostty").mkdir(parents=True)
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   XDG_DATA_HOME=str(home / ".local/share"), XDG_CACHE_HOME=str(home / ".cache"),
                   GDK_BACKEND="x11", TERM="xterm-ghostty", COLORTERM="truecolor")
        for key in ("TMUX", "TMUX_PANE", "PINFETCH_GHOSTTY"):
            env.pop(key, None)
        xvfb = subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        ghostty = None
        tmux_path = None
        server = None
        try:
            display = xvfb.stdout.readline().strip()
            if not display.isdigit():
                raise RuntimeError("Xvfb failed to allocate display")
            env["DISPLAY"] = f":{display}"
            env["READY"] = str(work / "ready")
            if name != "native":
                binary = SYSTEM_TMUX if name == "installed" else FIXED_TMUX
                tmux_path = work / "tmux.sock"
                pane_command = f"{shlex.quote(os.sys.executable)} {shlex.quote(str(ROOT / 'workload.py'))} {shlex.quote(env['READY'])} {SECONDS}"
                command = (f"{shlex.quote(binary)} -S {shlex.quote(str(tmux_path))} -f /dev/null new-session -d -x 120 -y 40 {pane_command}; "
                           f"{shlex.quote(binary)} -S {shlex.quote(str(tmux_path))} attach-session")
            else:
                command = f"{shlex.quote(os.sys.executable)} {shlex.quote(str(ROOT / 'workload.py'))} {shlex.quote(env['READY'])} {SECONDS}"
            start = time.monotonic()
            with (work / "ghostty.log").open("wb") as log:
                ghostty = subprocess.Popen(["ghostty", "--window-width=1000", "--window-height=650", "-e", "/bin/sh", "-c", command],
                                           env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            deadline = start + 10
            while time.monotonic() < deadline and not (work / "ready").exists():
                time.sleep(.02)
            startup = (time.monotonic() - start) * 1000 if (work / "ready").exists() else None
            workload_pid = int((work / "ready").read_text().split()[0]) if (work / "ready").exists() else None
            if tmux_path and tmux_path.exists():
                server = peer_pid(tmux_path)
                pane = subprocess.run([binary, "-S", str(tmux_path), "list-panes", "-F", "#{pane_pid}"],
                                      capture_output=True, text=True, env=env, timeout=2)
                pane_pid = int(pane.stdout.strip().splitlines()[0]) if pane.returncode == 0 else None
            else:
                pane_pid = None
            samples = []
            sample_start = time.monotonic()
            while time.monotonic() - sample_start < SECONDS:
                pids = sorted({ghostty.pid, xvfb.pid, *descendants(ghostty.pid), *([server] if server else []),
                               *([pane_pid] if pane_pid else []), *([workload_pid] if workload_pid else [])})
                row = {"t": round(time.monotonic() - sample_start, 1), "pids": {}}
                for pid in pids:
                    m = smaps(pid)
                    if m:
                        row["pids"][str(pid)] = m
                row["sum"] = {key: sum(x.get(key, 0) for x in row["pids"].values())
                              for key in ("Rss", "Pss", "USS", "SwapPss", "CPU_ticks", "Threads")}
                if tmux_path and tmux_path.exists():
                    q = subprocess.run([binary, "-S", str(tmux_path), "display-message", "-p", "#{history_all_bytes}"],
                                       capture_output=True, text=True, env=env, timeout=2)
                    row["grid"] = q.stdout.strip() if q.returncode == 0 else None
                samples.append(row)
                time.sleep(1)
            result = {"scenario": name, "repeat": repeat, "startup_ms": startup,
                      "server_pid": server, "workload_pid": workload_pid, "samples": samples,
                      "grid_first": samples[0].get("grid") if samples else None,
                      "grid_last": samples[-1].get("grid") if samples else None,
                      "memory_first": samples[0].get("sum") if samples else None,
                      "memory_last": samples[-1].get("sum") if samples else None}
            return result
        finally:
            if tmux_path:
                binary = SYSTEM_TMUX if name == "installed" else FIXED_TMUX
                subprocess.run([binary, "-S", str(tmux_path), "kill-server"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=3)
            if ghostty and ghostty.poll() is None:
                ghostty.terminate()
                try: ghostty.wait(timeout=3)
                except subprocess.TimeoutExpired: ghostty.kill(); ghostty.wait()
            if xvfb.poll() is None:
                xvfb.terminate()
                try: xvfb.wait(timeout=3)
                except subprocess.TimeoutExpired: xvfb.kill(); xvfb.wait()


if __name__ == "__main__":
    output = ROOT / "benchmark-results.jsonl"
    output.write_text("")
    for scenario in ("installed", "fixed", "native"):
        for repeat in range(1, 4):
            result = run_one(scenario, repeat)
            with output.open("a") as f:
                f.write(json.dumps(result) + "\n")
