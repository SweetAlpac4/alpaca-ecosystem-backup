"""Compile Mayrell's original pixel data and export the Codex TUI asset pack."""

import ctypes as c
import ctypes.util
import json
import plistlib
import re
import subprocess
import tempfile
from pathlib import Path

base = Path(__file__).resolve().parents[1] / "assets"
pet = base / "mayrell"
pet.mkdir(exist_ok=True)
source = (base / "mascot.rs").read_text()
poses = re.findall(r"^    (\w+),$", source.split("fn ink")[0], re.M)
assert len(poses) == 12
# The pixel generator is pure Rust. Omit just the terminal adapter.
code = source[source.index("#[derive") : source.index("/// Paint at native")]
code += (
    """
enum Color { Reset, Rgb(u8,u8,u8) }
fn main() {
    use std::io::Write;
    let mut result = Vec::new();
    for pose in ["""
    + ",".join("Pose::" + p for p in poses)
    + """] {
        for tick in 0..24 {
            let mut frame = Sprite::default();
            frame.portrait(pose, tick);
            for px in frame.0.into_iter().flatten() {
                result.extend(match ink(px) {
                    Color::Reset => [0;4],
                    Color::Rgb(r,g,b) => [r,g,b,255],
                });
            }
        }
    }
    std::io::stdout().write_all(&result).unwrap();
}
"""
)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "export"
    subprocess.run(
        ["rustc", "--edition=2024", "-Adead_code", "-o", exe, "-"], input=code.encode(), check=True
    )
    raw = subprocess.check_output([exe])
size = 30 * 28 * 4
assert len(raw) == len(poses) * 24 * size
frames, tracks = {}, {}
for pi, pose in enumerate(poses):
    ids = []
    for tick in range(24):
        start = (pi * 24 + tick) * size
        pixels = raw[start : start + size]
        ids.append(frames.setdefault(pixels, len(frames)))
    tracks[pose.lower()] = dict(frames=ids, fps=3, loop=True)
assert len(frames) <= 72
# Native CLI has five states. Extra tracks remain addressable for the TUI patch.
for name, pose in {
    "waiting": "approval",
    "review": "done",
    "failed": "error",
    "wave": "done",
    "waving": "done",
    "bounce": "idle",
    "jumping": "idle",
    "sad": "tired",
    "move_left": "searching",
    "move_right": "running",
    "running-left": "searching",
    "running-right": "running",
}.items():
    tracks[name] = tracks[pose]
tracks["review"] = dict(tracks["done"], frames=tracks["done"]["frames"][:9], loop=False)
w, h = 1536, 1872
sheet = bytearray(w * h * 4)
for index in range(72):
    pixels = list(frames)[index % len(frames)]
    x, y = index % 8 * 192 + 6, index // 8 * 208 + 20
    for j in range(28):
        row = b"".join(pixels[i : i + 4] * 6 for i in range(j * 120, j * 120 + 120, 4))
        for dy in range(6):
            offset = ((y + j * 6 + dy) * w + x) * 4
            sheet[offset : offset + len(row)] = row
webp = c.CDLL(ctypes.util.find_library("webp"))
buf = c.c_void_p()
webp.WebPEncodeLosslessRGBA.restype = c.c_size_t
n = webp.WebPEncodeLosslessRGBA(bytes(sheet), w, h, 4 * w, c.byref(buf))
assert n > 0
encoded = c.string_at(buf, n)
webp.WebPFree(buf)
webp.WebPDecodeRGBA.restype = c.c_void_p
decoded = webp.WebPDecodeRGBA(encoded, len(encoded), None, None)
assert decoded and c.string_at(decoded, len(sheet)) == sheet
webp.WebPFree(c.c_void_p(decoded))
(pet / "spritesheet.webp").write_bytes(encoded)
manifest = dict(
    id="mayrell",
    displayName="Mayrell",
    description="Alpaka hijau dengan bunga kecil",
    spritesheetPath="spritesheet.webp",
    frame=dict(width=192, height=208, columns=8, rows=9),
    animations=tracks,
)
(pet / "pet.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(
    f"{len(poses)} poses, {len(frames)} distinct frames, {len(tracks)} tracks, lossless RGBA verified"
)

palette = dict(
    TEXT="#e0def4",
    MUTED="#6e6a86",
    SOFT="#9a97b5",
    IRIS="#c4a7e7",
    FOAM="#9ccfd8",
    ROSE="#ea9a97",
    GOLD="#f6c177",
    ERR="#eb6f92",
    LEAF="#a8c69f",
    CREAM="#f2e8cf",
)
rules = [
    dict(
        settings=dict(
            background="#232136",
            foreground=palette["TEXT"],
            caret=palette["ROSE"],
            selection="#44415a",
            lineHighlight="#2a273f",
            gutterForeground=palette["MUTED"],
        )
    )
]
for scope, color, font in [
    ("comment, punctuation.definition.comment", "SOFT", "italic"),
    ("keyword, storage, storage.type, keyword.control", "IRIS", ""),
    ("string, markup.inserted, markup.raw", "LEAF", ""),
    ("constant, constant.numeric, constant.language", "GOLD", ""),
    ("entity.name.function, support.function, markup.heading", "ROSE", "bold"),
    (
        "entity.name.type, support.type, support.class, variable.language, markup.underline.link",
        "FOAM",
        "",
    ),
    ("variable, variable.parameter, entity.other.attribute-name", "CREAM", ""),
    ("punctuation, meta.separator", "SOFT", ""),
    ("invalid, markup.deleted", "ERR", ""),
    ("markup.changed, entity.name.tag", "GOLD", ""),
]:
    rules.append(dict(scope=scope, settings=dict(foreground=palette[color], fontStyle=font)))
(base / "mayrell.tmTheme").write_bytes(plistlib.dumps(dict(name="Mayrell", settings=rules)))
