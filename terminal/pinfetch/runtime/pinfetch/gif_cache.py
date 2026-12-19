"""Lossless local icat replay. Only pixels live on disk, never in the panel heap."""
import base64
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import time

LIMIT = 96 << 20
MAX_ENTRY = LIMIT // 2
MAX_HEADER = 256 << 10
# A frame's raw pixels, including alpha, are addressed by S (size) and O (offset).
FILE = re.compile(rb",t=t,([^;]*?,S=(\d+)[^;]*);([A-Za-z0-9+/=]+)(?=\x1b)")
NAME = re.compile(r"[0-9a-f]{64}\.frames")
TEMP = re.compile(rb"/(?:dev/shm|tmp)/kitty-tty-graphics-protocol-\d+")


def color(number):
    return b"\033[38:2:%d:%d:%dm" % tuple(number.to_bytes(3, "big"))


def retag(payload, old, new):
    # The third diacritic is unchanged because both IDs have high byte zero.
    return payload.replace(b",i=%d" % old, b",i=%d" % new).replace(color(old), color(new))


def key_for(path, command):
    exe = os.stat(command[0])
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256")
    options = [arg for arg in command[:-1] if not arg.startswith("--image-id=")]
    digest.update(repr((options, exe.st_size, exe.st_mtime_ns)).encode())
    return digest.hexdigest() + ".frames"


def reserve(root, required):
    # Never evict a file just handed to a terminal that may still be reading.
    entries = sorted((f.stat().st_mtime, f.stat().st_size, f) for f in root.iterdir()
                     if NAME.fullmatch(f.name))
    used = sum(size for _, size, _ in entries)
    for stamp, size, path in entries:
        if used + required <= LIMIT or time.time() - stamp < 60:
            break
        path.unlink()
        used -= size
    return used + required <= LIMIT


def pack(target, payload, image_id):
    """On any unsupported format leave icat's original transfer intact."""
    if color(image_id) not in payload or len(payload) > MAX_HEADER:
        return payload
    frames = []
    for match in FILE.finditer(payload):
        raw = base64.b64decode(match[3] + b"===")
        if not TEMP.fullmatch(raw):
            return payload
        src = Path(os.fsdecode(raw))
        info = src.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size != int(match[2]):
            return payload
        frames.append((src, info))
    if not frames or len(frames) != payload.count(b",t=t,"):
        return payload
    required = sum(info.st_size for _, info in frames) + MAX_HEADER + 8
    if required > MAX_ENTRY or not reserve(target.parent, required):
        return payload

    encoded = base64.b64encode(os.fsencode(target)).rstrip(b"=")
    pending = target.with_suffix(".part")
    offsets = {}
    replacements = []
    try:
        with pending.open("xb") as out:
            for src, info in frames:
                with src.open("rb") as frame:
                    digest = hashlib.file_digest(frame, "sha256").digest()
                    if digest not in offsets:
                        offsets[digest] = out.tell()
                        frame.seek(0)
                        while chunk := frame.read(65536):
                            out.write(chunk)
                    replacements.append(offsets[digest])
            offsets_iter = iter(replacements)
            def replace(match):
                return b",t=f,O=%d," % next(offsets_iter) + match[1] + b";" + encoded
            header = FILE.sub(replace, payload)
            if len(header) > MAX_HEADER:
                return payload
            out.write(header)
            out.write(image_id.to_bytes(4, "big") + len(header).to_bytes(4, "big"))
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    for src, info in frames:
        try:
            if os.path.samestat(info, src.lstat()):
                src.unlink()
        except OSError:
            pass
    return header


def replay(command, path, image_id):
    """Return None to let the caller use unmodified icat."""
    root = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "pinfetch/icat-v1"
    if not root.is_absolute():
        return None
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        return None
    target = root / key_for(path, command)
    with (root / ".lock").open("a") as lock:
        deadline = time.monotonic() + .5
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    return None
                time.sleep(.01)
        for tmp in root.glob("*.part"):
            if NAME.fullmatch(tmp.with_suffix(".frames").name):
                tmp.unlink()
        if target.exists() and target.stat().st_size >= 8:
            with target.open("rb") as cached:
                cached.seek(-8, 2)
                old = int.from_bytes(cached.read(4), "big")
                length = int.from_bytes(cached.read(4), "big")
                if 0 < length <= min(MAX_HEADER, cached.tell() - 8) and 0 < old < 2**24:
                    cached.seek(-8-length, 2)
                    header = cached.read(length)
                    if color(old) in header and b",t=f," in header:
                        target.touch()
                        return retag(header, old, image_id)
            target.unlink()
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, process_group=0)
        if result.returncode:
            return None
        try:
            return pack(target, result.stdout, image_id)
        except (OSError, ValueError):
            return result.stdout
