"""Private per-user Sonora transport. Each line is one UTF-8 JSON message."""
import fcntl
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import time

NOT_RUNNING = "Sonora belum berjalan"
MODE_COMMANDS = {"shuffle": "Shuffle", "shuffle-on": "ShuffleOn", "shuffle-off": "ShuffleOff",
                 "repeat": "Repeat", "repeat-off": "RepeatOff", "repeat-all": "RepeatAll",
                 "repeat-one": "RepeatOne", "sequential": "Sequential"}
MODE_ACTIONS = frozenset(MODE_COMMANDS.values())
REMOTE = {"play": "Play", "pause": "Pause", "toggle": "PlayPause",
          "next": "Next", "previous": "Previous", "stop": "Stop", **MODE_COMMANDS}


def playback_modes(command, shuffle, loop):
    """Resolve a control against MPRIS state. Ordering and repetition are independent."""
    if command == "Sequential":
        return False, "None"
    if command == "Shuffle":
        return not shuffle, loop
    if command in ("ShuffleOn", "ShuffleOff"):
        return command == "ShuffleOn", loop
    if command == "Repeat":
        return shuffle, {"None": "Playlist", "Playlist": "Track", "Track": "None"}[loop]
    return shuffle, {"RepeatOne": "Track", "RepeatAll": "Playlist", "RepeatOff": "None"}[command]


def config_value(name, limit=64):
    root = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "alpaca-sonora"
    try:
        with (root / name).open(encoding="utf-8") as source:
            value = source.read(limit + 1)
        return value.strip() if len(value) <= limit else ""
    except (OSError, UnicodeError):
        return ""


# Spectrum interval in milliseconds, then playing and resting mascot Hz.
PERFORMANCE = {"eco": (100, 2.5, 1.25), "balanced": (50, 5, 2.5),
               "performance": (40, 8, 5)}


def performance_profile(power_supply=Path("/sys/class/power_supply")):
    name = (os.getenv("SONORA_PERFORMANCE") or config_value("performance")).lower()
    if name == "auto":
        try:
            batteries = [device for device in power_supply.iterdir()
                         if (device / "type").read_text().strip() == "Battery"]
            name = "eco" if any((device / "status").read_text().strip() == "Discharging"
                                for device in batteries) else "balanced"
        except OSError:
            name = "balanced"
    return PERFORMANCE.get(name, PERFORMANCE["balanced"])


def encode(*message):
    return (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def connect(*, start=True):
    root = Path(os.getenv("XDG_RUNTIME_DIR") or "/tmp") / f"pinfetch-{os.getuid()}"
    if start:
        root.mkdir(mode=0o700, exist_ok=True)
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError(str(root))
    path = str(root / "sonora.sock")
    # Hold the directory lock through exec and for the lifetime of the listener.
    # The first client can connect immediately, even before Gio has loaded.
    with socket.socket(socket.AF_UNIX) as client:
        if not start:
            client.settimeout(3)
            client.connect(path)
            return client.dup()
        for _ in range(50):
            try:
                client.connect(path)
                return client.dup()
            except (FileNotFoundError, ConnectionRefusedError):
                pass
            lock = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
            try:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    time.sleep(.02)
                    continue
                Path(path).unlink(missing_ok=True)
                with socket.socket(socket.AF_UNIX) as listener:
                    listener.bind(path)
                    os.chmod(path, 0o600)
                    listener.listen(64)
                    fd = listener.fileno()
                    daemon = Path(__file__).with_name("sonora_daemon.py")
                    # setsid -f detaches from the pane. Reap the short-lived launcher.
                    subprocess.run(["/usr/bin/setsid", "-f", sys.executable, daemon, str(fd), str(lock)],
                                   pass_fds=(fd, lock), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            finally:
                os.close(lock)
    raise ConnectionError("Sonora IPC")
