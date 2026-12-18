#!/usr/bin/env python3
"""Run the public portfolio workload with an isolated WebDriver session."""
import argparse
import base64
from collections import defaultdict
import json
import os
from pathlib import Path
import signal
import socket
import statistics
import subprocess
import time
from urllib.request import Request, urlopen

TICKS = os.sysconf("SC_CLK_TCK")


def process_tree(root):
    pending = [root]
    seen = set()
    result = {}
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        proc = Path("/proc") / str(pid)
        try:
            for task in (proc / "task").iterdir():
                try:
                    pending.extend(map(int, (task / "children").read_text().split()))
                except (FileNotFoundError, ProcessLookupError):
                    continue
            stat = (proc / "stat").read_text().rsplit(")", 1)[1].split()
            fields = {}
            for line in (proc / "smaps_rollup").read_text().splitlines()[1:]:
                key, value = line.split(":", 1)
                fields[key] = int(value.split()[0])
            result[(pid, stat[19])] = (
                fields["Rss"], fields["Pss"],
                fields["Private_Clean"] + fields["Private_Dirty"],
                int(stat[11]) + int(stat[12]),
            )
        except (FileNotFoundError, ProcessLookupError):
            continue
    return result


def read_kib(lines):
    fields = {}
    for line in lines:
        key, separator, raw = line.partition(":")
        number, _, unit = raw.strip().partition(" ")
        if separator and number.isdecimal() and unit.strip() == "kB":
            fields[key] = int(number)
    return fields


def mapping_pss(lines):
    grouped = defaultdict(int)
    category = None
    for line in lines:
        columns = line.split(maxsplit=5)
        if line[:1].isalnum() and len(columns) >= 5 and "-" in columns[0]:
            address, perms = columns[:2]
            start, end = address.split("-", 1)
            if not (start and end and all(c in "0123456789abcdef" for c in start + end)):
                continue
            name = columns[5].strip() if len(columns) == 6 else ""
            if name.startswith(("/memfd:", "/dev/shm/", "[anon_shmem:", "/SYSV")):
                category = "shared_memory"
            elif name.startswith(("/dev/dri/", "anon_inode:")):
                category = "device_or_inode"
            elif not name or name.startswith("["):
                category = "anonymous_mapping"
            elif perms.endswith("s"):
                category = "shared_file_mapping"
            else:
                category = "private_file_mapping"
        elif category and line.startswith("Pss:"):
            grouped[category] += int(columns[1])
    return dict(grouped)


def graphics_fds(proc):
    clients = {}
    buffers = {}
    for fdinfo in (proc / "fdinfo").iterdir():
        try:
            fields = {}
            for line in fdinfo.read_text().splitlines():
                key, _, value = line.partition(":")
                fields[key] = value.strip()
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if "drm-client-id" in fields:
            clients[(fields.get("drm-pdev"), fields["drm-client-id"])] = {
                key: value for key, value in fields.items() if key.startswith("drm-")
            }
        if "exp_name" in fields and "size" in fields:
            identity = (fields["mnt_id"], fields["ino"])
            buffer = buffers.setdefault(identity, {
                "mount": int(fields["mnt_id"]), "inode": int(fields["ino"]),
                "exporter": fields["exp_name"], "bytes": int(fields["size"]),
                "references": int(fields["count"]) if "count" in fields else None, "fds": [],
            })
            buffer["fds"].append(int(fdinfo.name))
    return {"drm_clients": list(clients.values()), "dma_bufs": list(buffers.values())}


def memory_snapshot(root, detailed):
    rows = []
    for (pid, start_ticks) in sorted(process_tree(root)):
        proc = Path("/proc") / str(pid)
        try:
            name = (proc / "comm").read_text().strip()
            memory = read_kib((proc / "smaps_rollup").read_text().splitlines()[1:])
            row = {"pid": pid, "start_ticks": int(start_ticks), "name": name, "memory_kib": memory}
            if detailed:
                row["mapping_pss_kib"] = mapping_pss((proc / "smaps").read_text().splitlines())
                row.update(graphics_fds(proc))
            if int((proc / "stat").read_text().rsplit(")", 1)[1].split()[19]) == int(start_ticks):
                rows.append(row)
        except (FileNotFoundError, ProcessLookupError):
            continue
    return {"total_pss_kib": sum(row["memory_kib"]["Pss"] for row in rows), "processes": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser", choices=["ladybird", "firefox"])
    parser.add_argument("driver", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--windowed", action="store_true")
    parser.add_argument("--secondary", action="store_true")
    parser.add_argument("--skip-room", action="store_true",
                        help="Scroll through the biomes and close the tab without opening Personal Room.")
    parser.add_argument("--stats", action="store_true", help="Enable Ladybird's per-process stats logs.")
    parser.add_argument("--retention-cycles", type=int, default=0,
                        help="Measure each cycle at 60 s and the final cycle also at 30, 120 and 300 s.")
    parser.add_argument("--fixture", choices=["canvas2d", "webgl2"],
                        help="Run a local graphics diagnostic instead of the portfolio.")
    args = parser.parse_args()
    if args.retention_cycles < 0 or ((args.fixture or args.retention_cycles) and
                                     (not args.retention_cycles or not args.windowed)):
        parser.error("Retention measurements require positive --retention-cycles and --windowed.")

    if args.stats and args.browser != "ladybird":
        parser.error("--stats requires Ladybird")
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    env = os.environ.copy()
    options = ["--port", str(port)]
    capabilities = {}
    if args.browser == "ladybird":
        options += ["--listen-address", "127.0.0.1", "--profile-path", str(out / "profile")]
        if args.stats:
            options += ["--stats-log-dir", str(out / "stats")]
        if not args.windowed:
            env["QT_QPA_PLATFORM"] = "offscreen"
            options.append("--headless")
    else:
        options += ["--host", "127.0.0.1"]
        if not args.windowed:
            capabilities["moz:firefoxOptions"] = {"args": ["-headless"]}

    def request(path, payload=None, method=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(f"http://127.0.0.1:{port}{path}", data=data, method=method,
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=40) as response:
            return json.load(response)["value"]

    def record(stage, value):
        print(json.dumps({"stage": stage, "time_ns": time.monotonic_ns(), "value": value}), flush=True)

    def terminate(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate)
    with (out / "driver.log").open("w") as log:
        driver = subprocess.Popen([str(args.driver.absolute()), *options], env=env,
                                  stdout=log, stderr=log, start_new_session=True)
        session = None
        try:
            for _ in range(100):
                try:
                    request("/status")
                    break
                except OSError:
                    if driver.poll() is not None:
                        raise RuntimeError("Driver exited. See driver.log.")
                    time.sleep(0.1)
            session = "/session/" + request("/session", {
                "capabilities": {"alwaysMatch": capabilities},
            })["sessionId"]

            def call(path, payload=None, method=None):
                return request(session + path, payload, method)

            def js(script, *arguments):
                return call("/execute/sync", {"script": script, "args": arguments})

            def wait(script, seconds=15):
                deadline = time.monotonic() + seconds
                while time.monotonic() < deadline:
                    value = js(script)
                    if value:
                        return value
                    time.sleep(0.25)
                raise RuntimeError(f"Timed out: {script}")

            def sample(stage):
                if args.retention_cycles:
                    time.sleep(5)
                    return
                previous = process_tree(driver.pid)
                previous_at = time.monotonic()
                memory, cpu = [], []
                for _ in range(5):
                    time.sleep(1)
                    current = process_tree(driver.pid)
                    now = time.monotonic()
                    memory.append([sum(v[i] for v in current.values()) / 1024 for i in range(3)])
                    ticks = sum(current[p][3] - previous[p][3] for p in current.keys() & previous.keys())
                    cpu.append(100 * ticks / TICKS / (now - previous_at))
                    previous, previous_at = current, now
                record(stage, {
                    **{name: round(statistics.median(v), 2) for name, v in
                       zip(("rss_mib", "pss_mib", "uss_mib"), zip(*memory))},
                    "sample_peak_pss_mib": round(max(v[1] for v in memory), 2),
                    "cpu_percent": round(statistics.mean(cpu), 2), "processes": len(previous),
                    "by_process": process_details(previous),
                })

            def process_details(processes):
                details = []
                for (pid, _), values in sorted(processes.items()):
                    proc = Path("/proc") / str(pid)
                    try:
                        name = (proc / "comm").read_text().strip()
                        nodes = set()
                        for fd in (proc / "fd").iterdir():
                            try:
                                target = os.readlink(fd)
                                if target.startswith("/dev/dri/"):
                                    nodes.add(target)
                            except (FileNotFoundError, PermissionError):
                                continue
                    except (FileNotFoundError, PermissionError, ProcessLookupError):
                        continue
                    details.append([pid, name, round(values[1] / 1024, 2), sorted(nodes)])
                return details

            def shot(stage):
                if args.retention_cycles:
                    return
                (out / f"{stage}.png").write_bytes(base64.b64decode(call("/screenshot")))

            def click(selector):
                element = call("/element", {"using": "css selector", "value": selector})
                call(f"/element/{next(iter(element.values()))}/click", {})

            def frames(stage):
                times = call("/execute/async", {"args": [], "script": """
                    const done = arguments[0], times = [];
                    let previous;
                    function frame(now) {
                        if (previous !== undefined) times.push(now - previous);
                        previous = now;
                        if (times.length === 60) done(times);
                        else requestAnimationFrame(frame);
                    }
                    requestAnimationFrame(frame);
                """})
                record(stage, {"median_ms": statistics.median(times),
                               "p95_ms": sorted(times)[56]})

            def set_viewport():
                target = (1100, 620)
                for _ in range(5):
                    width, height, dpr = js("return [innerWidth, innerHeight, devicePixelRatio]")
                    if abs(width - target[0]) <= 2 and abs(height - target[1]) <= 2:
                        return [width, height, dpr]
                    rect = call("/window/rect")
                    call("/window/rect", {"width": rect["width"] + target[0] - width,
                                          "height": rect["height"] + target[1] - height})
                    time.sleep(0.2)
                raise RuntimeError(f"Could not set comparable viewport, current {width} × {height}")

            def portfolio():
                start = time.monotonic()
                call("/url", {"url": "https://alpaca.web.id/"})
                wait("return !!document.querySelector('.loading__play:not([disabled])')")
                record("loading_ready", {
                    "wall_s": round(time.monotonic() - start, 2),
                    "viewport": js("return [innerWidth, innerHeight, devicePixelRatio]"),
                    "navigation_ms": js("return performance.getEntriesByType('navigation')[0]?.loadEventEnd"),
                })
                shot("loading")
                click(".loading__play")
                wait("return !!document.querySelector('.game-map-toggle')")
                shot("overworld")
                sample("entered")
                if not args.retention_cycles:
                    record("capabilities", js("""
                        const canvas = document.createElement('canvas');
                        const gl = arguments[0] ? canvas.getContext('webgl2') : null;
                        const debug = gl?.getExtension('WEBGL_debug_renderer_info');
                        const result = {
                            webgl2: arguments[0] ? !!gl : null,
                            renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : null,
                            backdropFilter: CSS.supports('backdrop-filter', 'blur(1px)'),
                            fontLoaded: document.fonts.check('16px Monocraft'),
                            jukebox: document.querySelector('.alpi-jukebox')?.dataset.playback,
                        };
                        gl?.getExtension('WEBGL_lose_context')?.loseContext();
                        return result;
                    """, not args.skip_room))
                for index, world in enumerate(("cave", "deep-dark", "nether", "the-end"), 1):
                    js("const el = document.querySelector('.world');"
                       "el.scrollTo({top: arguments[0] * el.clientHeight, behavior:'smooth'})", index)
                    frames(world)
                    record(f"{world}_position", js("const el = document.querySelector('.world');"
                                                   "return [el.scrollTop, el.clientHeight]"))
                    shot(world)
                if not args.skip_room:
                    click(".game-map-toggle")
                    status = wait("""
                        return document.querySelector('.personal-room[open]:not([data-status=loading])')?.dataset.status;
                    """)
                    record("room_status", status)
                    shot("room")
                    sample("room")
                    click(".personal-room__laptop")
                    wait("return !!document.querySelector('.personal-room__shortcut')")
                    click(".personal-room__shortcut")
                    click(".room-games__game")
                    wait("return !!document.querySelector('.game-world canvas')")
                    shot("worldcanvas")
                    sample("worldcanvas")
                    click(".game-world__play")
                    sample("minigame_or_transition")
                    shot("minigame")
                    click(".personal-room__exit")
                sample("portfolio_idle")

            if args.windowed or args.browser == "firefox":
                call("/window/rect", {"width": 1280, "height": 810})
            call("/timeouts", {"pageLoad": 25000, "script": 15000})
            baseline = call("/window")
            call("/url", {"url": "about:blank"})
            if args.retention_cycles:
                time.sleep(20)
                record("retention_baseline", memory_snapshot(driver.pid, detailed=True))
            else:
                sample("blank")

            for cycle in range(1, (args.retention_cycles or 1) + 1):
                tab = call("/window/new", {"type": "tab"})["handle"]
                call("/window", {"handle": tab})
                if args.retention_cycles:
                    viewport = set_viewport()
                    record("cycle_start", {"cycle": cycle, "viewport": viewport})
                if args.fixture:
                    fixture = Path(__file__).with_name("retention-fixtures") / f"{args.fixture}.html"
                    encoded = base64.b64encode(fixture.read_bytes()).decode("ascii")
                    call("/url", {"url": "data:text/html;base64," + encoded})
                    status = wait("return window.fixtureResult")
                    record("fixture_result", status)
                    if not status["ok"]:
                        raise RuntimeError(f"Fixture failed: {status}")
                    time.sleep(5)
                    record("fixture_active", memory_snapshot(driver.pid, detailed=True))
                else:
                    portfolio()

                call("/window", method="DELETE")
                closed_at = time.monotonic()
                if call("/window/handles") != [baseline]:
                    raise RuntimeError("Expected only the original blank window after closing the workload.")
                call("/window", {"handle": baseline})
                if args.retention_cycles:
                    delays = (30, 60, 120, 300) if cycle == args.retention_cycles else (60,)
                    for delay in delays:
                        time.sleep(max(0, closed_at + delay - time.monotonic()))
                        elapsed = time.monotonic() - closed_at
                        record("retention_after_close", {"cycle": cycle, "target_s": delay,
                               "elapsed_s": round(elapsed, 3), **memory_snapshot(
                                   driver.pid, detailed=delay != 60 or cycle in (1, args.retention_cycles))})
                else:
                    sample("after_close")
                    if args.browser == "ladybird":
                        time.sleep(25)
                        sample("after_close_30s")
            if args.secondary:
                for name, url in (
                    ("chatgpt", "https://chatgpt.com/"),
                    ("github", "https://github.com/LadybirdBrowser/ladybird"),
                    ("wikipedia", "https://en.wikipedia.org/wiki/Canvas_element"),
                    ("youtube", "https://www.youtube.com/"),
                ):
                    call("/url", {"url": url})
                    record(name, js("return {host: location.host, title: document.title}"))
                    shot(name)
        finally:
            if session:
                try:
                    request(session, method="DELETE")
                except OSError:
                    pass
            if driver.poll() is None:
                os.killpg(driver.pid, signal.SIGTERM)
                try:
                    driver.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(driver.pid, signal.SIGKILL)
                    driver.wait()


if __name__ == "__main__":
    main()
