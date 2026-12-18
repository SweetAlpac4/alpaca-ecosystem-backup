"""Exercise the actual launcher and WebExtension with no account or live conversation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "apps/ladybird/controls/run"


@unittest.skipUnless(Path("/opt/ladybird/bin/ladybird").exists() and Image, "Ladybird and Pillow required")
class ChatGPTTests(unittest.TestCase):
    def test_conversation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "fixture"
            fixture.mkdir()
            shutil.copyfile(ROOT / "tests/ladybird_chatgpt.js", fixture / "fixture.js")
            (fixture / "manifest.json").write_text(json.dumps({
                "manifest_version": 3, "name": "Offline thread", "version": "1",
                "content_scripts": [{"matches": ["https://chatgpt.com/*"], "js": ["fixture.js"],
                                     "run_at": "document_end"}],
            }))
            page = root / "page.html"
            page.write_text("<!doctype html><body></body>")
            mapping = root / "map.json"
            for enabled in (True, False):
                url = "https://chatgpt.com/" + ("test" if enabled else "disabled")
                mapping.write_text(json.dumps({"substitutions": [
                    {"url": url, "file": str(page), "content_type": "text/html", "status_code": 200}
                ]}))
                shot = root / f"{enabled}.png"
                run = subprocess.run([
                    RUN, "--temporary-profile", "--headless", "--screenshot-delay", "5" if enabled else "2",
                    "--screenshot-path", shot, "--resource-map", mapping, "--load-extension", fixture, url,
                ], env=dict(os.environ, QT_QPA_PLATFORM="offscreen", LADYBIRD_CHATGPT=str(int(enabled))),
                    capture_output=True, text=True, timeout=20)
                self.assertEqual(run.returncode, 0, run.stderr)
                with Image.open(shot) as image:
                    if image.convert("RGB").getpixel((10, 10)) != (0, 128, 64):
                        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as failure:
                            image.save(failure, "PNG")
                        self.fail(f"See {failure.name} for the failed check. {run.stderr}")


if __name__ == "__main__":
    unittest.main()
