#!/usr/bin/python3
"""Synthetic Soloist control-plane test. Run under dbus-run-session."""

import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sys
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]


def fixture_player():
    import argparse
    import gi
    gi.require_version("Soup", "3.0")
    from gi.repository import GLib, GLibUnix, Soup

    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--cache-size", type=int, required=True)
    parser.add_argument("--device-name", required=True)
    parser.add_argument("--ws", required=True)
    args = parser.parse_args()
    assert args.ws == "127.0.0.1:0" and args.cache_size == 128
    assert args.cache_dir == Path.home() / "fixture-cache"
    loop = GLib.MainLoop()
    server = Soup.Server()
    peers = set()

    def connected(_, __, ___, peer):
        peers.add(peer)
        peer.send_text(json.dumps(dict(type="auth_state", logged_in=True, is_active=True)))

    def disconnect():
        for peer in peers:
            if peer.get_state() == Soup.WebsocketState.OPEN:
                peer.close(1011, None)
        return False

    server.add_websocket_handler("/", None, None, connected)
    server.listen_local(0, Soup.ServerListenOptions.IPV4_ONLY)
    port = server.get_uris()[0].get_port()
    tmp = args.data_dir / "port.tmp"
    tmp.write_text(str(port))
    tmp.replace(args.data_dir / "ws.port")
    (args.data_dir / "fixture.pid").write_text(str(os.getpid()))
    GLibUnix.signal_add_full(0, signal.SIGUSR1, disconnect)
    GLibUnix.signal_add_full(0, signal.SIGTERM, loop.quit)
    loop.run()


def wait_for(test, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = test()
        if result:
            return result
        time.sleep(.03)
    raise RuntimeError("Timed out waiting for isolated Soloist lifecycle")


def run(root, failure):
    from unittest.mock import patch
    sys.path.insert(0, str(REPO / "terminal/sonora/config"))
    from sonora_ipc import connect, encode

    runtime = root / "run"
    runtime.mkdir(mode=0o700)
    data = root / ".local/share/alpaca-sonora/soloist"
    data.mkdir(mode=0o700, parents=True)
    player = root / ".local/bin/soloist"
    player.parent.mkdir(parents=True)
    shutil.copyfile(__file__, player)
    player.chmod(0o700)
    marker = data / "fixture.pid"
    pids = set()

    def ready(stream):
        messages = []
        try:
            for line in iter(stream.readline, b""):
                message = json.loads(line)
                messages.append(message)
                if message[0] == "status" and message[2].startswith("Spasi untuk"):
                    return
        except TimeoutError:
            pass
        raise RuntimeError(f"Soloist fixture did not connect: {messages}")

    def new_pid(old=0):
        try:
            pid = int(marker.read_text())
            if pid != old and (Path("/proc") / str(pid) / "comm").read_text().strip() == "soloist":
                pids.add(pid)
                return pid
        except (OSError, ValueError):
            pass
        return None

    with patch.dict(os.environ, HOME=str(root), XDG_RUNTIME_DIR=str(runtime), XDG_DATA_HOME="",
                    XDG_CONFIG_HOME="", XDG_CACHE_HOME="", SONORA_AUDIO_CACHE_MB="128",
                    SONORA_AUDIO_CACHE_DIR=str(root / "fixture-cache")):
        with connect() as client:
            client.settimeout(12)
            with client.makefile("rb") as stream:
                client.sendall(encode("spotify", False, False))
                ready(stream)
                original = wait_for(new_pid)
                os.kill(original, failure)
                replacement = wait_for(lambda: new_pid(original))
                ready(stream)
                assert replacement != original
        endpoint = runtime / f"pinfetch-{os.getuid()}/sonora.sock"
        wait_for(lambda: not endpoint.exists())
        wait_for(lambda: all(not (Path("/proc") / str(pid)).exists() for pid in pids))


if __name__ == "__main__":
    if Path(sys.argv[0]).name == "soloist":
        fixture_player()
    else:
        for interruption in (signal.SIGUSR1, signal.SIGKILL):
            with tempfile.TemporaryDirectory(prefix="sonora-ws-") as directory:
                run(Path(directory), interruption)
            print(f"Soloist fixture recovered after {interruption.name}")
