"""Size, shrink and draw images using the Kitty graphics protocol."""

import fcntl
import os
import shutil
import struct
import subprocess
import termios
from pathlib import Path

from pinfetch import paths

MAX_PIXELS = 320          # images are made at most this wide/tall when added
BIG_FILE = 6 * 1024 ** 2  # GIFs over this size also lose every second frame


def kitten_cmd():
    exe = shutil.which("kitten")
    if exe:
        return [exe]
    kitty = shutil.which("kitty")
    return [kitty, "+kitten"] if kitty else None


def pixel_size(path):
    """(width, height) of a GIF, PNG or JPG, or None if unknown."""
    try:
        with open(path, "rb") as f:
            head = f.read(32)
            if head[:6] in (b"GIF87a", b"GIF89a"):
                return struct.unpack("<HH", head[6:10])
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", head[16:24])
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    marker = f.read(2)
                    if len(marker) < 2 or marker[0] != 0xFF:
                        return None
                    size = struct.unpack(">H", f.read(2))[0]
                    if marker[1] in (0xC0, 0xC1, 0xC2):
                        f.read(1)
                        h, w = struct.unpack(">HH", f.read(4))
                        return w, h
                    f.seek(size - 2, 1)
    except (OSError, struct.error):
        return None
    return None


def cell_pixels(columns, rows, tmux=False):
    """Size of one cell in pixels. Falls back to 10x20."""
    if tmux:
        try:
            _, _, width, height = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8))
            if width and height and columns and rows:
                return width / columns, height / rows
        except OSError:
            pass
        return 10.0, 20.0

    cmd = kitten_cmd()
    if cmd:
        try:
            out = subprocess.run(cmd + ["icat", "--print-window-size"], capture_output=True,
                                 text=True, timeout=3).stdout.strip()
            w, h = (int(x) for x in out.split("x"))
            if w and h and columns and rows:
                return w / columns, h / rows
        except (ValueError, subprocess.SubprocessError, OSError):
            pass
    return 10.0, 20.0


def box_for(path, rows, cell_w, cell_h):
    """How many columns an image needs to be `rows` tall, keeping its shape."""
    size = pixel_size(path) or (1, 1)
    ratio = size[0] / size[1]
    return max(1, round(rows * cell_h * ratio / cell_w))


def place(path, cols, rows, x, y, image_id=None):
    """Draw the image at a fixed cell position without moving the cursor."""
    cmd = kitten_cmd()
    if not cmd:
        return False
    options = ["--transfer-mode=file"]
    if image_id is not None:
        columns, lines = os.get_terminal_size()
        cell_w, cell_h = cell_pixels(columns, lines, tmux=True)
        # Large GIF frame streams through tmux can arrive incomplete in Ghostty.
        remote = os.getenv("SSH_CONNECTION") or os.getenv("SSH_TTY")
        transfer = "file" if Path(path).suffix.lower() == ".gif" and not remote else "stream"
        options = [
            "--passthrough=tmux", f"--transfer-mode={transfer}", f"--image-id={image_id}",
            f"--use-window-size={columns},{lines},{round(columns * cell_w)},{round(lines * cell_h)}",
        ]
        rows = min(rows, lines - y)
        if rows < 1:
            return False
    os.write(1, b"\x1b7")
    try:
        command = cmd + ["icat", "--stdin=no", "--scale-up", *options,
                         f"--place={cols}x{rows}@{x}x{y}", str(path)]
        if (image_id and image_id < 2**24 and transfer == "file"
                and os.environ.get("PINFETCH_GHOSTTY") == "1"
                and os.environ.get("PINFETCH_GIF_CACHE", "1") != "0"):
            from pinfetch.gif_cache import replay
            try:
                data = replay(command, Path(path), image_id)
            except (OSError, ValueError):
                data = None
            if data is not None:
                remaining = memoryview(data)
                while remaining:
                    remaining = remaining[os.write(1, remaining):]
                return True
        result = subprocess.run(command, stderr=subprocess.DEVNULL, timeout=30)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        os.write(1, b"\x1b8")


def clear(image_id=None):
    if image_id is not None:
        delete = f"\x1b_Ga=d,d=I,i={image_id},q=2;\x1b\\"
        escaped = delete.replace("\x1b", "\x1b\x1b")
        os.write(1, f"\x1bPtmux;{escaped}\x1b\\".encode("ascii"))
        return
    cmd = kitten_cmd()
    if cmd:
        subprocess.run(cmd + ["icat", "--stdin=no", "--clear"], stderr=subprocess.DEVNULL)


def add(source, *, shrink=False):
    """Copy an image into ~/.config/pinfetch/images, preserving the original by default.

    Returns (new_path, message).
    """
    source = Path(os.path.expanduser(source)).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"No file at {source}")
    if not pixel_size(source):
        raise ValueError("This does not look like a GIF, PNG or JPG file.")

    paths.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    target = paths.IMAGES_DIR / source.name
    if target.resolve() == source:
        return target, "Image is already in the pinfetch folder."

    w, h = pixel_size(source)
    big = max(w, h) > MAX_PIXELS or source.stat().st_size > BIG_FILE
    if big and shrink:
        done, note = _shrink(source, target)
        if done:
            before = source.stat().st_size / 1024 ** 2
            after = target.stat().st_size / 1024 ** 2
            return target, f"Made the image smaller ({before:.1f} MB to {after:.1f} MB). {note}".strip()
        shutil.copyfile(source, target)
        return target, ("The image is big and could not be made smaller "
                        "(install Pillow or ImageMagick for that). It may load slowly.")
    shutil.copyfile(source, target)
    return target, "Image copied."


def _shrink(source, target):
    try:
        return _shrink_pillow(source, target)
    except ImportError:
        pass
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        result = subprocess.run([magick, str(source), "-coalesce", "-resize",
                                 f"{MAX_PIXELS}x{MAX_PIXELS}>", "-layers", "Optimize", str(target)],
                                capture_output=True)
        return result.returncode == 0, ""
    return False, ""


def _shrink_pillow(source, target):
    from PIL import Image, ImageSequence  # optional dependency

    img = Image.open(source)
    scale = min(1.0, MAX_PIXELS / max(img.size))
    size = (max(1, round(img.size[0] * scale)), max(1, round(img.size[1] * scale)))
    frames = getattr(img, "n_frames", 1)
    if frames <= 1:
        mode = "RGBA" if target.suffix.lower() == ".png" else "RGB"
        img.convert(mode).resize(size, Image.LANCZOS).save(target)
        return True, ""

    skip = source.stat().st_size > BIG_FILE and frames > 60
    out, durations = [], []
    for i, frame in enumerate(ImageSequence.Iterator(img)):
        duration = frame.info.get("duration", 80)
        if skip and i % 2:
            durations[-1] += duration
            continue
        out.append(frame.convert("RGB").resize(size, Image.LANCZOS)
                   .quantize(colors=128, dither=Image.Dither.NONE))
        durations.append(duration)
    out[0].save(target, save_all=True, append_images=out[1:], duration=durations,
                loop=0, optimize=True)
    return True, "Kept every second frame to make it lighter." if skip else ""
