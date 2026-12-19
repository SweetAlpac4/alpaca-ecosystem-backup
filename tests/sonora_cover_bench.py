"""Measure one artwork reader in isolation. Run under Linux from the checkout root."""
import gc
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve() / "terminal/sonora"
sys.path.insert(0, str(root / "config"))
import sonora_catalog
from gi.repository import GLib, Gio, Soup


def uss():
    lines = Path("/proc/self/smaps_rollup").read_text().splitlines()
    return sum(int(line.split()[1]) for line in lines if line.startswith(("Private_Clean:", "Private_Dirty:")))


def run():
    from unittest.mock import patch
    image = (root / "desktop/alpacasonora.png").read_bytes()
    context = GLib.MainContext.default()
    headers = SimpleNamespace(get_content_length=lambda: len(image))
    message = SimpleNamespace(add_flags=lambda flags: None, get_status=lambda: 200,
                              get_response_headers=lambda: headers)
    session = SimpleNamespace(send_async=lambda m, priority, request, cb: cb(session, None),
                              send_finish=lambda result: stream)
    samples = []
    with tempfile.TemporaryDirectory() as tmp, patch.object(Soup.Message, "new", lambda *args: message):
        player = SimpleNamespace(cache=Path(tmp), meta={}, cover="https://i.scdn.co/image/test",
                                 session=session, changed=lambda: None)
        for _ in range(61):
            stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(image))
            sonora_catalog.fetch_cover(player, player.cover)
            while not stream.is_closed():
                context.iteration(True)
            assert player.art.read_bytes() == image
            player.art.unlink()
            samples.append(uss())
        gc.collect()
        print(dict(first=samples[0], last=samples[-1], peak=max(samples), after_gc=uss()))


if __name__ == "__main__":
    run()
