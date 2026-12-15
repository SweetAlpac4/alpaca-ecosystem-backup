"""Exercise the actual TUI in a private tmux server against loopback SSE."""

import hashlib
import http.server
import json
import os
import shlex
import subprocess as sp
import sys
import tempfile
import threading
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
binary = Path(sys.argv[1]).absolute()
stock = Path.home() / ".codex/packages/standalone/current/bin/codex"
baseline = "--stock" in sys.argv
report = root / "tests" / ("stock" if baseline else "patched")
report.mkdir(exist_ok=True, parents=True)


class Responses(http.server.BaseHTTPRequestHandler):
    calls = 0

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not self.path.endswith("/responses"):
            self.send_error(404)
            return
        Responses.calls += 1
        n = Responses.calls
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def send(kind, **kwargs):
            data = json.dumps(dict(type="response." + kind, **kwargs))
            self.wfile.write(("data: " + data + "\n\n").encode())
            self.wfile.flush()

        rid = "resp_" + str(n)
        send("created", response={"id": rid})
        if n == 1:
            item = dict(
                type="function_call",
                call_id="call_1",
                name="exec_command",
                arguments=json.dumps({"cmd": "printf mayrell-local", "login": False}),
            )
        else:
            time.sleep(2)
            item = dict(
                type="message",
                role="assistant",
                id="msg_1",
                content=[dict(type="output_text", text="**Selesai** · Mayrell lokal berhasil.")],
            )
        send("output_item.done", item=item)
        send(
            "completed",
            response=dict(id=rid, usage=dict(input_tokens=15, output_tokens=12, total_tokens=27)),
        )


def run():
    env = dict(
        PATH=os.environ["PATH"],
        HOME=os.environ["HOME"],
        USER=os.environ.get("USER", Path.home().name),
        LANG="C.UTF-8",
        SHELL="/bin/bash",
        CODEX_HOME=str(tmp),
        COLORTERM="truecolor",
        TERM="xterm-256color",
    )

    def cli(program, *args):
        return sp.check_output([program, *args], text=True, cwd=tmp, env=env, timeout=20)

    def tm(*args):
        return cli("tmux", "-S", str(tmp / "tmux.sock"), *args)

    def capture():
        return tm("capture-pane", "-p", "-t", "%0")

    def wait(marker, seconds=20):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            screen = capture()
            if marker in screen:
                return screen
            time.sleep(0.2)
        raise RuntimeError(f"Expected {marker} after {Responses.calls} mock requests.\n" + screen)

    def save(name, text):
        (report / (name + ".txt")).write_text(text)

    def keys(*args):
        tm("send-keys", "-t", "%0", *args)

    for arg in ("--version", "--help", "features", "exec", "resume", "app-server", "fork"):
        args = [arg] + (
            [] if arg.startswith("-") else ["list"] if arg == "features" else ["--help"]
        )
        assert cli(binary, *args) == cli(stock, *args), arg
    print("Matching CLI help, features and version", flush=True)
    tm(
        "-f",
        "/dev/null",
        "new-session",
        "-d",
        "-x",
        "146",
        "-y",
        "48",
        "-s",
        "check",
        "exec " + shlex.quote(str(binary)) + " --no-daemon",
    )
    try:
        tm("set-option", "status", "off")
        tm("split-window", "-vbf", "-l", "25%", "sleep 240")
        tm("split-window", "-t", "%0", "-h", "-l", "30%", "sleep 240")
        tm("select-pane", "-t", "%0")
        welcome = wait("Ask Codex" if baseline else "Mau mengerjakan")
        time.sleep(1.2)
        welcome = capture()
        save("start", welcome)
        if not baseline:
            assert all(
                s in welcome for s in ["MAYRELL", "OpenAI Codex", "Pesan", "/model", "/resume", "▀"]
            ), welcome
            assert any(capture() != welcome or time.sleep(0.3) for _ in range(14)), "frozen pet"
        frames = list((tmp / "cache/tui-pets/frame-cache/custom-mayrell").rglob("frame_*.png"))
        assert len(frames) == 72, len(frames)
        print("72 native frames loaded", flush=True)
        for width, height in [(90, 28), (48, 19), (148, 53)]:
            tm("resize-window", "-x", str(width), "-y", str(height))
            time.sleep(0.7)
            view = capture()
            assert "panic" not in view and ("›" in view or "Pesan" in view), view
            save("window-" + str(width), view)
        keys("/sta")
        save("slash", wait("/status"))
        keys("Escape")
        time.sleep(0.35)
        keys("C-u")
        keys("Periksa tampilan")
        time.sleep(0.5)
        keys("Enter")
        activity = wait("printf" if baseline else "Aktivitas")
        save("activity", activity)
        final = wait("Mayrell lokal berhasil")
        time.sleep(0.7)
        final = capture()
        save("chat", final)
        assert Responses.calls >= 2
        if not baseline:
            assert "Kamu" in final and "✿ Mayrell" in final, final
        if "f2 to view" in final:
            keys("F2")
            time.sleep(0.65)
            save("warnings", capture())
            keys("Escape")
            time.sleep(0.3)
        keys("/status")
        time.sleep(0.35)
        keys("Enter")
        time.sleep(1.0)
        status = capture()
        save("status", status)
        assert "Model" in status or "Session" in status or "Context window" in status, status
        assert len(tm("list-panes").splitlines()) == 3
        print("Resize, slash menu, activity, reply, /status and pane boundaries passed", flush=True)
    finally:
        tm("kill-server")
    if (
        not baseline
        and binary.parent.name == "bin"
        and binary.parent.parent.parent == root / "releases"
    ):
        with binary.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        (binary.parent.parent / "tested.sha256").write_text(digest + "\n")


with (
    tempfile.TemporaryDirectory(prefix="mayrell-tui-", dir=root / "tests") as data,
    http.server.ThreadingHTTPServer(("127.0.0.1", 0), Responses) as server,
):
    tmp = Path(data)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    settings = f'''model_provider = "local_ui"
model = "gpt-5.4"
[model_providers.local_ui]
name = "Local UI test"
base_url = "http://127.0.0.1:{server.server_port}/v1"
wire_api = "responses"
[projects."{tmp}"]
trust_level = "trusted"
'''
    (tmp / "config.toml").write_text(settings + (root / "assets/tui.toml").read_text())
    (tmp / "auth.json").write_text('{"OPENAI_API_KEY":"sk-offline-test"}')
    for dirname, file in [("pets", "mayrell"), ("themes", "mayrell.tmTheme")]:
        (tmp / dirname).mkdir()
        (tmp / dirname / file).symlink_to(root / "assets" / file)
    run()
