"""Collect system info with `fastfetch --format json` and turn it into short text."""

import json
import os
import shutil
import subprocess
import time

from pinfetch import children

MODULES = {
    "host": "Host",
    "cpu": "CPU",
    "gpu": "GPU",
    "memory": "Memory",
    "disk": "Disk",
    "os": "OS",
    "kernel": "Kernel",
    "packages": "Packages",
    "de": "DE",
    "wm": "WM",
    "display": "Display",
    "uptime": "Uptime",
    "battery": "Battery",
}

GIB = 1024 ** 3


def fastfetch_path():
    return shutil.which("fastfetch")


def collect(keys):
    """Return {key: text} for the wanted keys. Missing info becomes "n/a"."""
    raw = {}
    wanted = [MODULES[k] for k in keys if k in MODULES]
    exe = fastfetch_path()
    if exe and wanted:
        try:
            out = children.capture(
                [exe, "--format", "json", "-s", ":".join(wanted)],
                text=True, timeout=10,
            ).stdout
            for item in json.loads(out or "[]"):
                if "result" in item:
                    raw[item.get("type")] = item["result"]
        except (subprocess.SubprocessError, ValueError, OSError):
            pass

    result = {}
    for key in keys:
        try:
            result[key] = FORMATTERS[key](raw.get(MODULES.get(key)))
        except Exception:
            result[key] = "n/a"
    return result


def _host(r):
    name = r.get("name") or r.get("family") or "n/a"
    version = r.get("version")
    return f"{name} ({version})" if version and version not in name else name


def _cpu(r):
    text = r["cpu"]
    cores = (r.get("cores") or {}).get("logical")
    if cores:
        text += f" ({cores})"
    freq = (r.get("frequency") or {}).get("max")
    if freq:
        text += f" @ {freq / 1000:.2f} GHz"
    return text


def _gpu(r):
    gpu = r[0]
    kind = gpu.get("type")
    return f"{gpu['name']} [{kind}]" if kind and kind != "Unknown" else gpu["name"]


def _memory(r):
    used, total = r["used"], r["total"]
    return f"{used / GIB:.2f} GiB / {total / GIB:.2f} GiB ({used * 100 // total}%)"


def _disk(r):
    disks = r if isinstance(r, list) else [r]
    disk = next((d for d in disks if d.get("mountpoint") == "/"), disks[0])
    total = disk["bytes"]["total"]
    used = total - disk["bytes"]["free"]
    fs = disk.get("filesystem") or ""
    return f"{used / GIB:.2f} GiB / {total / GIB:.2f} GiB ({used * 100 // total}%) {fs}".strip()


def _os(r):
    return r.get("prettyName") or r.get("name")


def _kernel(r):
    return f"{r.get('name', '')} {r.get('release', '')}".strip()


def _packages(r):
    return f"{r['all']} packages"


def _named(r):
    name = r.get("prettyName") or r.get("processName")
    version = r.get("version")
    return f"{name} {version}" if version else name


def _display(r):
    d = r[0]
    out = d.get("output") or d.get("scaled") or {}
    text = f"{out.get('width')}x{out.get('height')}"
    hz = out.get("refreshRate")
    return f"{text} @ {round(hz)} Hz" if hz else text


def _uptime(r):
    seconds = int(r["uptime"] / 1000) if r else int(float(open("/proc/uptime").read().split()[0]))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    mins = rest // 60
    parts = []
    if days:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    parts.append(f"{mins} min{'s' if mins != 1 else ''}")
    return ", ".join(parts)


def _battery(r):
    if not r:
        return "no battery"
    bat = r[0]
    status = bat.get("status") or ""
    if not isinstance(status, str):
        status = ", ".join(status)
    return f"{round(bat['capacity'])}% {status}".strip()


def _datetime(_r):
    return time.strftime("%d/%m/%Y - %H:%M %Z")


def _shell(_r):
    shell = os.path.basename(os.environ.get("SHELL", "")) or "n/a"
    return shell


def _terminal(_r):
    return "kitty" if os.environ.get("KITTY_WINDOW_ID") else os.environ.get("TERM", "n/a")


FORMATTERS = {
    "host": _host,
    "cpu": _cpu,
    "gpu": _gpu,
    "memory": _memory,
    "disk": _disk,
    "os": _os,
    "kernel": _kernel,
    "packages": _packages,
    "de": _named,
    "wm": _named,
    "display": _display,
    "uptime": _uptime,
    "battery": _battery,
    "datetime": _datetime,
    "shell": _shell,
    "terminal": _terminal,
}
