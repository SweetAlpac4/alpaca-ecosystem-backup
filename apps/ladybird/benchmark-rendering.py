#!/usr/bin/env python3
"""Run the public portfolio workload with an isolated WebDriver session."""
import argparse
import base64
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
    args = parser.parse_args()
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

            if args.windowed or args.browser == "firefox":
                call("/window/rect", {"width": 1280, "height": 810})
            call("/timeouts", {"pageLoad": 25000, "script": 15000})
            baseline = call("/window")
            call("/url", {"url": "about:blank"})
            sample("blank")
            tab = call("/window/new", {"type": "tab"})["handle"]
            call("/window", {"handle": tab})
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
            call("/window", method="DELETE")
            if call("/window/handles") != [baseline]:
                raise RuntimeError("Expected only the original blank tab after closing the portfolio tab.")
            call("/window", {"handle": baseline})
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
