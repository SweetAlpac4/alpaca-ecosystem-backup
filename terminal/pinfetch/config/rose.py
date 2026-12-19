"""Rosé Pine panel for Pinfetch's command layout."""

import getpass
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

package_dir = str(Path.home() / ".local/share/kitty-pinfetch")
if package_dir not in sys.path:
    sys.path.insert(0, package_dir)
from pinfetch import children
from pinfetch import config, ghostty, layout

theme_file = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "ghostty/auto/theme.ghostty"
try:
    theme = theme_file.read_text(encoding="utf-8").strip()
except OSError:
    theme = ""

if theme == "theme = Rose Pine Mist":
    ROSE = "\033[31m"
    SOFT = "\033[90m"
    RULE = "\033[38;2;94;89;116m"
    SYSTEM_ICON = "\033[34m"
    METRIC_COLORS = {"Memory": SYSTEM_ICON, "Disk": "\033[33m", "Battery": "\033[36m"}
    CLOCK_SHADES = (ROSE, "\033[95m", "\033[35m", SYSTEM_ICON)
elif theme == "theme = Rose Pine Dawn":
    ROSE = "\033[38;2;162;65;96m"
    SOFT = "\033[38;2;113;104;134m"
    RULE = "\033[38;2;196;182;191m"
    SYSTEM_ICON = ROSE
    METRIC_COLORS = {}
    CLOCK_SHADES = (ROSE,) * 4
else:
    ROSE = "\033[38;2;244;155;177m"
    SOFT = "\033[38;2;175;169;198m"
    RULE = "\033[38;2;117;111;144m"
    SYSTEM_ICON = "\033[38;2;181;154;245m"
    METRIC_COLORS = {
        "Memory": SYSTEM_ICON,
        "Disk": "\033[38;2;238;170;129m",
        "Battery": "\033[38;2;120;209;194m",
    }
    CLOCK_SHADES = (ROSE, "\033[38;2;230;151;202m", "\033[38;2;209;151;228m", SYSTEM_ICON)

TEXT = "\033[39m"
RESET = "\033[0m"
BOLD = "\033[1m"
ITALIC = "\033[3m"

# Four terminal rows, eight pixels high.
DIGITS = {
    "0": ("▗▄▄▄▖", "█   █", "█   █", "▝▀▀▀▘"),
    "1": (" ▗▄  ", "  █  ", "  █  ", " ▀▀▀ "),
    "2": ("▄▄▄▄▖", "▗▄▄▄█", "█    ", "▀▀▀▀▀"),
    "3": ("▄▄▄▄▖", " ▄▄▄█", "    █", "▀▀▀▀▘"),
    "4": ("▄   ▄", "█▄▄▄█", "    █", "    ▀"),
    "5": ("▗▄▄▄▄", "█▄▄▄▖", "    █", "▀▀▀▀▘"),
    "6": ("▗▄▄▄▄", "█▄▄▄▖", "█   █", "▝▀▀▀▘"),
    "7": ("▄▄▄▄▖", "   ▄▛", "  ▄▛ ", "  ▀  "),
    "8": ("▗▄▄▄▖", "█▄▄▄█", "█   █", "▝▀▀▀▘"),
    "9": ("▗▄▄▄▖", "█▄▄▄█", "    █", "▀▀▀▀▘"),
    ":": (" ", "▄", "▄", " "),
}


def read_system():
    try:
        result = children.capture(
            ["fastfetch", "--format", "json", "-s", "Host:OS:CPU:Uptime:Memory:Disk:Battery"],
            text=True, timeout=4, check=True,
        )
        return {m["type"]: m["result"] for m in json.loads(result.stdout) if "result" in m}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def system_rows(data):
    model = data.get("Host", {}).get("name", "")
    system = data.get("OS", {}).get("prettyName", "Linux").split(" (")[0]
    cpu = data.get("CPU", {})
    processor = cpu.get("cpu", "n/a").replace("(R)", "")
    cores = cpu.get("cores", {}).get("physical")
    if cores:
        processor += f" · {cores} cores"
    hours, minutes = divmod(data.get("Uptime", {}).get("uptime", 0) // 60000, 60)
    uptime = f"{hours}h {minutes:02}m" if hours else f"{minutes}m"
    shell = Path(os.getenv("SHELL", "sh")).name
    terminal = "Ghostty" if os.getenv("PINFETCH_GHOSTTY") else os.getenv("TERM_PROGRAM", "")
    heading = f"{ROSE}󰌢  {BOLD}{getpass.getuser()}{RESET}"
    if model:
        heading += f"{RULE}  /  {TEXT}{model}"
    details = [
        ("", "OS", system),
        ("", "CPU", processor),
        ("", "Shell", " · ".join(filter(None, (shell, terminal)))),
        ("󰥔", "Uptime", uptime if "Uptime" in data else "n/a"),
    ]
    return heading, [f"{SYSTEM_ICON}{icon}  {SOFT}{label:8}{TEXT}{value}" for icon, label, value in details]


def resources(data):
    disks = data.get("Disk", [])
    root = next((d for d in disks if d.get("mountpoint") == "/"), {})
    stats = [("", "Memory", data.get("Memory", {})), ("", "Disk", root.get("bytes", {}))]
    for icon, label, stat in stats:
        used, total = stat.get("used", 0), stat.get("total", 0)
        if total:
            digits = 1 if total < 100 * 2**30 else 0
            amount = f"{used / 2**30:.{digits}f} / {total / 2**30:.{digits}f} GiB"
            yield icon, label, amount, round(used * 100 / total)
        else:
            yield icon, label, "n/a", None
    battery = next(iter(data.get("Battery", [])), {})
    power = battery.get("status") or "n/a"
    if isinstance(power, list):
        power = ", ".join(power)
    capacity = battery.get("capacity")
    yield "󰁹", "Battery", power, round(capacity) if capacity is not None else None


def meter(percent, size, color):
    full = round(size * (percent or 0) / 100)
    track = "─" if METRIC_COLORS else "━"
    return color + "━" * full + RULE + track * (size - full) + RESET


def clock_rows(now):
    for row, shade in enumerate(CLOCK_SHADES):
        yield shade + " ".join(DIGITS[ch][row] for ch in now.strftime("%H:%M")) + RESET
    yield ""
    yield SOFT + now.strftime("%A, %d %b %Y").center(25) + RESET


def quote(note, width):
    if not note:
        return ""
    if layout.width(note) + 2 > width:
        return ROSE + ITALIC + layout.cut(note, width) + RESET
    margin = (width - layout.width(note) - 2) // 2
    line = "─" * max(0, margin - 3)
    gap = " " * min(3, margin)
    return f"{RULE}{line}{gap}{ROSE}“{ITALIC}{TEXT}{note}{RESET}{ROSE}”{gap}{RULE}{line}{RESET}"


def pad(text, width):
    text = layout.cut(text, width)
    return text + " " * (width - layout.width(text))


def metrics_rows(metrics, width, compact=False):
    for icon, label, value, percent in metrics:
        color = METRIC_COLORS.get(label, ROSE)
        number = f"{percent:3}%" if percent is not None else " n/a"
        number_color = METRIC_COLORS.get(label, TEXT)
        label_color = SOFT if compact and not METRIC_COLORS else number_color
        key = f"{color}{icon}  {label_color}{label:8}"
        if compact:
            bar = meter(percent, width - 33, color)
            yield f"{key}{bar} {number_color}{number}  {SOFT}{layout.cut(value, 15):>15}"
        else:
            field = width - 17
            yield f"{key}{SOFT}{layout.cut(value, field):>{field}}  {number_color}{BOLD}{number}{RESET}"
            yield meter(percent, width, color)


def render(width, note):
    now = datetime.now().astimezone()
    if ghostty.in_session() and ghostty._tmux(
            "show-options", "-wqv", "-t", ghostty.pane(), "@pinfetch_github") == "1":
        from contributions import calendar_rows
        yield from calendar_rows(width, theme, now, ROSE, SOFT, BOLD, RESET)
        return
    data = read_system()
    heading, details = system_rows(data)
    metrics = resources(data)
    if width < 68:
        yield pad(heading, width - 5) + ROSE + BOLD + now.strftime("%H:%M")
        yield from details[:-1]
        date = now.strftime("%d %b %Y")
        yield pad(details[-1], width - len(date)) + SOFT + date
        yield from metrics_rows(metrics, width, compact=True)
        yield quote(note, width)
        return

    big_clock = width >= 98
    base_width = 90 if big_clock else 64
    gap = min(8, max(3, (width - base_width) // 3))
    left = 32 if width < 104 else 35
    middle = width - left - gap - (25 + gap if big_clock else 0)
    system = [heading, RULE + "─" * left, *details]
    clock = clock_rows(now) if big_clock else [""] * 6
    yield ""
    for info, usage, time in zip(system, metrics_rows(metrics, middle), clock):
        yield (" " * gap).join([pad(info, left), usage, time]).rstrip()
    yield ""
    if not big_clock:
        date = now.strftime("%a %d %b %Y  %H:%M %Z")
        yield pad(quote(note, width - len(date) - 3), width - len(date)) + ROSE + date
    else:
        yield quote(note, width)


def content_width(cfg):
    # Pinfetch captures stdout. The input terminal still has the pane dimensions.
    try:
        columns = os.get_terminal_size(0).columns
    except OSError:
        columns = 0
    if not columns:
        columns = int(os.environ.get("COLUMNS") or 159)
    image_width = cfg["image_size"].partition("x")[0]
    # Leave Pinfetch room for the GIF, its two-cell inset and three-cell gap.
    space = columns - 5 - (int(image_width) if image_width.isdigit() else 35)
    if not cfg["image"] or space < 40:
        return max(1, min(116, columns - 4))
    return min(116, max(39, space - 3))


def lines(cfg):
    width = content_width(cfg)
    return [layout.cut(line, width) + RESET for line in render(width, cfg["note_text"])]


if __name__ == "__main__":
    for line in lines(config.load()):
        print(line)
