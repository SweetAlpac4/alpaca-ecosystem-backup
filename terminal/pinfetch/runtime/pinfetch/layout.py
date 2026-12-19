"""Build the text on the right side of the panel.

Kinds of content (the `content` setting):
  preset:NAME        a built-in layout (see PRESETS)
  boxes:PATH         your own boxes, written in a small text file
  fastfetch:PATH     your own fastfetch config
  cmd:COMMAND        the output of any command
  none               no text at all (only the image)

The presets are written in the same format as your own boxes file, so
`pinfetch boxes` can copy one for you to start from.
"""

import os
import re
import subprocess
import unicodedata
from pathlib import Path

from pinfetch import children
from pinfetch import sysinfo

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)")
RESET = "\x1b[0m"
TEXT = "\x1b[39m"
MAX_WIDTH = 60          # longest row when a box has no fixed width
COLUMN_GAP = 3

COLORS = {"black": 0, "red": 1, "green": 2, "yellow": 3, "blue": 4,
          "magenta": 5, "purple": 5, "cyan": 6, "white": 7}


def color(n):
    """Terminal palette color 0-7, so boxes follow the terminal theme."""
    return f"\x1b[{30 + n}m"


def width(text):
    """How many cells the text takes on screen (ignores colors, counts wide chars as 2)."""
    plain = ANSI.sub("", text)
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in plain)


def cut(text, limit):
    """Shorten text to `limit` cells. Colors are dropped from lines that get cut."""
    if width(text) <= limit:
        return text
    plain = ANSI.sub("", text)
    used = 0
    for index, ch in enumerate(plain):
        used += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
        if used >= limit:
            return plain[:index] + "…"
    return plain + "…"


# --- presets -------------------------------------------------------------------

PRESETS = {
    "compact": {
        "about": "Two boxes (system and session) and a note box. About 12 rows tall.",
        "boxes": """\
[System]
tag = PC
color = red
show = host, cpu, memory, disk

[Session]
tag = OS
color = blue
show = os, uptime, battery, datetime

---

[{note_title}]
text = {note}
width = 24
height = 4
align = center
""",
    },
    "minimal": {
        "about": "One small box. About 6 rows tall.",
        "boxes": """\
[System]
tag = OS
color = blue
show = os, uptime, memory, datetime
""",
    },
    "full": {
        "about": "Four boxes with most of the info, and a note box. About 26 rows tall.",
        "boxes": """\
[Hardware]
tag = PC
color = red
show = host, cpu, gpu, memory, disk

[Software]
tag = OS
color = blue
show = os, kernel, packages, terminal, shell

[Desktop]
tag = DE
color = magenta
show = de, wm, display

[Session]
tag = UP
color = green
show = uptime, battery, datetime

---

[{note_title}]
text = {note}
width = 24
height = 5
align = center
""",
    },
}

BOXES_HELP = """\
# pinfetch boxes
#
# This file decides the boxes next to the image. Change it, save it,
# and the panel updates by itself (at the next refresh).
# Check it for mistakes with:  pinfetch doctor
#
# How it works:
#   [Title]          starts a new box. [] makes a box with no title.
#   ---              starts a new column to the right.
#
# Inside a box (all optional, use as many lines as you want):
#   show   = cpu, memory     system info, one row each (list below)
#   text   = any text        one row of text
#   cmd    = date +%A        the output of a command (one row per line)
#   tag    = PC              short label on the first row (adds the tree lines)
#   color  = red             tag color: red green yellow blue magenta cyan white
#   width  = 24              fixed width inside the box (long text wraps)
#   height = 4               fixed number of rows
#   align  = center          left or center
#   border = no              no border and no title (yes by default)
#
# You can also put info inside text, like:  text = RAM {memory}
# {note} and {note_title} come from the main config (pinfetch note).
#
# System info you can use:
#   {keys}

"""


# --- reading a boxes file --------------------------------------------------------

class Box:
    def __init__(self, title):
        self.title = title
        self.rows = []          # (kind, value): kind is show, text or cmd
        self.tag = ""
        self.color = 3
        self.width = 0
        self.height = 0
        self.align = "left"
        self.border = True


def parse(text):
    """Turn a boxes file into columns of boxes. Returns (columns, problems)."""
    columns = [[]]
    problems = []
    box = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if re.fullmatch(r"-{3,}", line):
            if columns[-1]:
                columns.append([])
            box = None
            continue
        if line.startswith("[") and line.endswith("]"):
            box = Box(line[1:-1].strip())
            columns[-1].append(box)
            continue
        if "=" not in line:
            problems.append(f"line {number}: '{line}' is not 'key = value', [Title] or ---")
            continue
        if box is None:
            problems.append(f"line {number}: put a [Title] line before '{line}'")
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        key = key.lower()
        if key == "show":
            for name in (v.strip().lower() for v in value.split(",")):
                if name in sysinfo.FORMATTERS:
                    box.rows.append(("show", name))
                elif name:
                    problems.append(f"line {number}: unknown info '{name}'")
        elif key in ("text", "cmd"):
            box.rows.append((key, value))
        elif key == "tag":
            box.tag = value
        elif key == "color":
            if value.lower() in COLORS:
                box.color = COLORS[value.lower()]
            elif value.isdigit() and int(value) < 8:
                box.color = int(value)
            else:
                problems.append(f"line {number}: unknown color '{value}'")
        elif key in ("width", "height"):
            if value.isdigit():
                setattr(box, key, int(value))
            else:
                problems.append(f"line {number}: {key} must be a number")
        elif key == "align":
            if value.lower() in ("left", "center"):
                box.align = value.lower()
            else:
                problems.append(f"line {number}: align must be left or center")
        elif key == "border":
            box.border = value.lower() not in ("no", "n", "false", "off", "0")
        else:
            problems.append(f"line {number}: unknown setting '{key}'")
    columns = [c for c in columns if c]
    return columns, problems


def check_file(path):
    """Problems in a boxes file, as a list of short messages."""
    try:
        text = Path(os.path.expanduser(path)).read_text(encoding="utf-8")
    except OSError as exc:
        return [f"cannot read {path}: {exc.strerror}"]
    columns, problems = parse(text)
    if not columns and not problems:
        problems.append("the file has no boxes")
    return problems


# --- drawing boxes -----------------------------------------------------------------

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _fill(text, info, cfg):
    def swap(m):
        key = m.group(1)
        if key == "note":
            return cfg.get("note_text", "")
        if key == "note_title":
            return cfg.get("note_title", "") or "Note"
        if key in info:
            return info[key]
        return m.group(0)
    return PLACEHOLDER.sub(swap, text)


def _needed_keys(columns):
    keys = set()
    for column in columns:
        for box in column:
            for kind, value in box.rows:
                if kind == "show":
                    keys.add(value)
                elif kind == "text":
                    keys.update(k for k in PLACEHOLDER.findall(value) if k in sysinfo.FORMATTERS)
            keys.update(k for k in PLACEHOLDER.findall(box.title) if k in sysinfo.FORMATTERS)
    return sorted(keys)


def _box_lines(box, info, cfg):
    """The text rows of one box, before the border is added."""
    rows = []
    for kind, value in box.rows:
        if kind == "show":
            rows.append(info.get(value, "n/a"))
        elif kind == "text":
            filled = _fill(value, info, cfg)
            if box.width and width(filled) > box.width:
                import textwrap
                rows += textwrap.wrap(ANSI.sub("", filled), box.width) or [""]
            else:
                rows.append(filled)
        else:
            rows += _run_lines(value, shell=True)
    return rows


def _decorate(box, rows):
    """Add the tag and tree lines, and keep every row inside the width."""
    limit = box.width or MAX_WIDTH
    out = []
    for i, row in enumerate(rows):
        if box.tag:
            if i == 0:
                prefix = "□" + box.tag
            elif i == len(rows) - 1:
                prefix = " └─"
            else:
                prefix = " ├─"
            row = cut(row, limit - width(prefix) - 1)
            out.append(color(box.color) + prefix + " " + TEXT + row + RESET)
        else:
            out.append(TEXT + cut(row, limit) + RESET)
    return out


def _fit_height(box, rows):
    if not box.height:
        return rows
    rows = rows[:box.height]
    missing = box.height - len(rows)
    if box.align == "center":
        top = missing // 2
        return [""] * top + rows + [""] * (missing - top)
    return rows + [""] * missing


def _align(row, inner, how):
    space = inner - width(row)
    if how == "center":
        return " " * (space // 2) + row + " " * (space - space // 2)
    return row + " " * space


def _frame(box, rows, inner, border_color):
    if not box.border:
        return [_align(r, inner, box.align) for r in rows]
    title = box.title
    fill = inner + 2 - width(title)
    top = border_color + "┌" + "─" * (fill // 2) + title + "─" * (fill - fill // 2) + "┐"
    out = [top]
    for row in rows:
        out.append(border_color + "│ " + RESET + _align(row, inner, box.align) + border_color + " │")
    out.append(border_color + "└" + "─" * (inner + 2) + "┘" + RESET)
    return out


def render_boxes(text, cfg):
    columns, problems = parse(text)
    if problems:
        return ["pinfetch: the boxes file has mistakes:"] + ["  " + p for p in problems[:8]] + \
               ["Run 'pinfetch doctor' to see them all."]
    info = sysinfo.collect(_needed_keys(columns))
    border_color = color(3)

    drawn_columns = []
    for column in columns:
        built = []
        for box in column:
            box.title = _fill(box.title, info, cfg)
            rows = _box_lines(box, info, cfg)
            if not any(ANSI.sub("", r).strip() for r in rows):
                continue                       # skip empty boxes (like an empty note)
            built.append((box, _fit_height(box, _decorate(box, rows))))
        if not built:
            continue
        inner = max(max((width(r) for r in rows), default=0) for _b, rows in built)
        inner = max([inner] + [b.width for b, _r in built] +
                    [width(b.title) + 4 for b, _r in built if b.border])
        lines = []
        for box, rows in built:
            lines += _frame(box, rows, inner, border_color)
        drawn_columns.append(lines)

    if not drawn_columns:
        return []
    height = max(len(c) for c in drawn_columns)
    out = []
    for i in range(height):
        parts = []
        for n, column in enumerate(drawn_columns):
            col_width = max(width(l) for l in column)
            cell = column[i] if i < len(column) else ""
            is_last = n == len(drawn_columns) - 1
            parts.append(cell + RESET + ("" if is_last else " " * (col_width - width(cell) + COLUMN_GAP)))
        out.append("".join(parts).rstrip())
    return out


def preset_text(name):
    return PRESETS.get(name, PRESETS["compact"])["boxes"]


def boxes_file_text(start_from="compact"):
    """A new boxes file: the help text, then a preset to start from."""
    keys = ", ".join(sysinfo.FORMATTERS)
    return BOXES_HELP.replace("{keys}", keys) + preset_text(start_from)


# --- other kinds of content ----------------------------------------------------------

def _run_lines(command, shell=False):
    try:
        out = children.capture(command, text=True, timeout=15, shell=shell,
                             env=dict(os.environ, CLICOLOR_FORCE="1")).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        return [f"pinfetch: could not run the command ({exc})"]
    lines = out.rstrip("\n").split("\n")
    while lines and not ANSI.sub("", lines[-1]).strip():
        lines.pop()
    return lines


def render(cfg):
    """Return the content as a list of lines (they may contain colors)."""
    spec = cfg.get("content", "preset:compact").strip()
    kind, _, value = spec.partition(":")
    kind = kind.strip().lower()
    value = value.strip()

    if kind in ("none", ""):
        return []
    if kind == "preset":
        return render_boxes(preset_text(value or "compact"), cfg)
    if kind == "boxes":
        path = Path(os.path.expanduser(value or "~/.config/pinfetch/boxes.conf"))
        try:
            return render_boxes(path.read_text(encoding="utf-8"), cfg)
        except OSError:
            return [f"pinfetch: cannot read {path}", "Run 'pinfetch boxes' to make one."]
    if kind == "fastfetch":
        exe = sysinfo.fastfetch_path()
        if not exe:
            return ["pinfetch: fastfetch is not installed."]
        return _run_lines([exe, "-c", os.path.expanduser(value), "--logo", "none", "--pipe", "false"])
    if kind == "cmd":
        return _run_lines(value, shell=True)
    return [f"pinfetch: unknown content '{spec}'.",
            "Use preset:NAME, boxes:PATH, fastfetch:PATH, cmd:COMMAND or none."]
