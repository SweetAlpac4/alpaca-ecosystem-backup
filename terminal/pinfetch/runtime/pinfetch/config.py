"""Read and write the user config file (~/.config/pinfetch/config).

The format is simple: one `key = value` per line. Lines that start with
`#` are comments. Values are taken as they are (no quotes needed).
"""

from pinfetch import paths

DEFAULTS = {
    "image": "",
    "image_size": "auto",
    "image_position": "left",
    "content": "preset:compact",
    "note_title": "Note",
    "note_text": "Stay curious.",
    "refresh": "60",
    "auto_start": "yes",
}

TEMPLATE = """\
# kitty-pinfetch config
# Change a value, then open a new kitty window (or run: pinfetch toggle twice).
# You can also change most values with the pinfetch command, for example:
#   pinfetch image ~/Pictures/cat.gif
#   pinfetch preset minimal
#   pinfetch note "Finish the thesis"

# Image on the left. A GIF, PNG or JPG. Leave empty for no image.
image = {image}

# Image size in cells, like 24x12. "auto" makes it as tall as the boxes
# (or 12 rows when there are no boxes).
image_size = {image_size}

# Where the image goes: left or right of the boxes.
# With content = none you can also use center.
image_position = {image_position}

# What to show next to the image:
#   preset:compact          built-in boxes (compact, minimal, full)
#   boxes:~/.config/pinfetch/boxes.conf
#                           your own boxes (run: pinfetch boxes)
#   fastfetch:~/my.jsonc    your own fastfetch config
#   cmd:cal                 the output of any command
#   none                    nothing, only the image
content = {content}

# The note box ({{note}} in a boxes file, used by the compact and full presets).
note_title = {note_title}
note_text = {note_text}

# Update the info every N seconds. 0 turns updates off.
refresh = {refresh}

# Open the panel in new kitty tabs (with remote control on) or when
# starting a Ghostty panel session (yes or no).
auto_start = {auto_start}
"""


def load():
    cfg = dict(DEFAULTS)
    try:
        text = paths.CONFIG_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        return cfg
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        cfg[key.strip()] = value.strip()
    return cfg


def save(updates):
    """Change some keys and keep the rest of the file (and its comments) as it is."""
    paths.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not paths.CONFIG_FILE.exists():
        values = dict(DEFAULTS)
        values.update(updates)
        paths.CONFIG_FILE.write_text(TEMPLATE.format(**values), encoding="utf-8")
        return

    lines = paths.CONFIG_FILE.read_text(encoding="utf-8").splitlines()
    left = dict(updates)
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in left:
            lines[i] = f"{key} = {left.pop(key)}"
    for key, value in left.items():
        lines.append(f"{key} = {value}")
    paths.CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def as_int(cfg, key, default):
    try:
        return int(cfg.get(key, default))
    except (TypeError, ValueError):
        return default


def is_yes(value):
    return str(value).strip().lower() in ("yes", "y", "true", "on", "1")
