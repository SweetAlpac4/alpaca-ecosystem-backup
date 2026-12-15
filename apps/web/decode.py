"""Decode Firefox JPEG frames straight into reusable Ghostty RGB buffers."""
import ctypes as ct
import io
import mmap
from pathlib import Path
import sys

folder = Path(sys.argv[1])
source = sys.stdin.buffer
slots = {}
ptr, num = ct.c_void_p, ct.c_int
ip = ct.POINTER(num)

def turbo():
    runtime = Path.home()/'.local/share/flatpak/runtime/org.gnome.Platform/x86_64'
    for name in ['libturbojpeg.so.0', *sorted(runtime.glob('*/active/files/lib/x86_64-linux-gnu/libturbojpeg.so.0'), reverse=True)]:
        try:
            lib = ct.CDLL(str(name))
            lib.tjInitDecompress.restype = ptr
            lib.tjDecompressHeader3.argtypes = [ptr, ptr, ct.c_ulong, ip, ip, ip, ip]
            lib.tjDecompress2.argtypes = [ptr, ptr, ct.c_ulong, ptr, num, num, num, num, num]
            handle = lib.tjInitDecompress()
            if handle:
                return lib, handle
        except (OSError, AttributeError):
            continue
    return None, None

lib, handle = turbo()
def decode(frame, index):
    path = folder / f'{index}.rgb'
    if not lib:
        from PIL import Image
        with Image.open(io.BytesIO(frame)) as image:
            path.write_bytes(image.tobytes() if image.mode == 'RGB' else image.convert('RGB').tobytes())
            return image.size
    w, h, sub, color = (num() for _ in range(4))
    if lib.tjDecompressHeader3(handle, frame, len(frame), w, h, sub, color):
        raise ValueError()
    size = w.value * h.value * 3
    if not 0 < size <= 100_000_000:
        raise ValueError()
    if index not in slots or len(slots[index]) != size:
        if index in slots:
            slots.pop(index).close()
            path.unlink(missing_ok=True)
        with path.open('w+b') as f:
            f.truncate(size)
            slots[index] = mmap.mmap(f.fileno(), size)
    dest = ct.addressof(ct.c_char.from_buffer(slots[index]))
    if lib.tjDecompress2(handle, frame, len(frame), dest, w, 0, h, 0, 0):
        raise ValueError()
    return w.value, h.value

index = 0
while size := source.read(4):
    frame = source.read(int.from_bytes(size, 'big'))
    try:
        print(index, *decode(frame, index), flush=True)
        index = (index + 1) % 6
    except (OSError, ValueError):
        print('error', flush=True)
