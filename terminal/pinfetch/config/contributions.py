"""GitHub contribution calendar for Pinfetch's alternate Ghostty view."""

from datetime import date
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from pinfetch import children

QUERY = """query {
  viewer {
    login
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}"""
LEVELS = ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
WEEKDAYS = ("", "Sen", "", "Rab", "", "Jum", "")
CACHE = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "pinfetch" / "github.json"


def fetch():
    response = children.capture(
        ["gh", "api", "graphql", "--hostname", "github.com", "-f", "query=" + QUERY],
        text=True, check=True, timeout=5,
        env=dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1"),
    )
    viewer = json.loads(response.stdout)["data"]["viewer"]
    weeks = viewer["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [[day["date"], day["contributionCount"], LEVELS.index(day["contributionLevel"])]
            for week in weeks for day in week["contributionDays"]]
    return {"login": viewer["login"], "days": days, "updated": time.time()}


def load():
    """Share one hourly snapshot between tabs. Back off after a failed request."""
    snapshot = {}
    try:
        snapshot = json.loads(CACHE.read_text())
        if not isinstance(snapshot, dict):
            snapshot = {}
        if time.time() < snapshot.get("retry", 0):
            return snapshot
    except (OSError, ValueError, TypeError):
        snapshot = {}
    try:
        CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with CACHE.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                snapshot = fetch()
                delay = 3600
            except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
                delay = 300
            snapshot["retry"] = time.time() + delay
            temp = tempfile.NamedTemporaryFile(mode="w", dir=CACHE.parent, delete=False)
            try:
                with temp:
                    json.dump(snapshot, temp)
                os.replace(temp.name, CACHE)
            finally:
                Path(temp.name).unlink(missing_ok=True)
    except OSError:
        pass
    return snapshot


def weeks_for(days):
    """Use Sunday as the first column day, including partial weeks at both ends."""
    weeks = []
    for stamp, count, level in days:
        day = date.fromisoformat(stamp)
        if (not isinstance(count, int) or count < 0
                or not isinstance(level, int) or not 0 <= level < len(LEVELS)):
            raise ValueError("Invalid contribution day")
        weekday = (day.weekday() + 1) % 7
        if not weeks or weekday == 0:
            weeks.append([None] * 7)
        weeks[-1][weekday] = (day, count, level)
    return weeks


def month_labels(weeks):
    # Give a new month priority over a short sliver of the preceding month.
    labels = [" "] * (2 * len(weeks))
    last = -4
    for i, week in enumerate(weeks):
        day = next(cell[0] for cell in week if cell)
        if i == 0 and len(weeks) > 1:
            following = next(cell[0] for cell in weeks[1] if cell)
            if following.month != day.month:
                continue
        if i and day.day > 7:
            continue
        pos = min(2 * i, len(labels) - 3)
        if pos - last >= 4:
            labels[pos:pos + 3] = MONTHS[day.month - 1]
            last = pos
    return "".join(labels).rstrip()


def calendar_rows(width, theme, now, rose, soft, bold, reset):
    snapshot = load()
    try:
        login = snapshot["login"]
        if not re.fullmatch(r"[A-Za-z0-9-]+", login):
            raise ValueError("Invalid GitHub login")
        stale = time.time() - snapshot.get("updated", 0) >= 3600
        weeks = weeks_for(snapshot["days"])
        if not weeks:
            raise ValueError("Empty calendar")
    except (TypeError, ValueError, KeyError):
        yield from ("", "", rose + bold + "  GitHub" + reset, "",
                    "Cek koneksi dan jalankan gh auth login.", "",
                    soft + "Ctrl+b g  Kembali ke sistem" + reset, "", reset)
        return

    # Quiet empty cells and four steps from pine to foam.
    if theme in ("theme = Rose Pine Mist", "theme = Rose Pine Dawn"):
        shades = ("157;150;178", "102;138;143", "63;116;119", "23;95;91", "3;61;60")
    else:
        shades = ("64;61;85", "48;100;99", "57;141;126", "89;185;151", "159;232;184")
    colors = [f"\033[38;2;{rgb}m" for rgb in shades]
    full = len(weeks)
    weeks = weeks[-max(1, (width - 5) // 2):]
    total = sum(day[1] for week in weeks for day in week if day)
    period = "12 bulan" if len(weeks) == full else f"{len(weeks)} minggu"
    indent = " " * max(0, (width - 5 - len(weeks) * 2) // 2)
    user = f"  {login}   "
    detail = f" kontribusi · {period}"
    spare = width - len(str(total)) - len(detail)
    if len(user) > spare:
        user = "  " if spare >= 3 else ""
    heading = f"{rose}{bold}{user}{reset}{bold}{total}{reset}{soft}{detail}"
    clock = now.strftime("%H:%M")
    hint = "Data tersimpan" if stale else "Ctrl+b g  Sistem"
    spare -= len(user)
    right = ""
    if spare >= len(hint) + 12:
        right = soft + hint + "    " + rose + clock
        spare -= len(hint) + 9
    elif spare >= 7:
        right = rose + clock
        spare -= 5
    yield heading + reset + " " * max(0, spare) + right + reset

    yield indent + "     " + soft + month_labels(weeks) + reset
    for index, label in enumerate(WEEKDAYS):
        cells = []
        for week in weeks:
            day = week[index]
            cells.append(colors[day[2]] + "■ " if day else "  ")
        yield indent + soft + label.ljust(5) + "".join(cells) + reset
