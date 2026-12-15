"""Exercise the checkout as a new laptop without network or personal accounts."""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home uji"
        self.home.mkdir()
        self.bin = self.home / ".local/bin"
        self.env = {"HOME": str(self.home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}

    def install(self, *args):
        return subprocess.run(
            [sys.executable, "-B", ROOT / "restore.py", "--home", self.home, *args],
            cwd=self.home.parent, env=self.env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    def test_repeat_restore(self):
        rc = self.home / ".zshrc"
        rc.write_text("alias test_local='true'\n")
        rc.chmod(0o600)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in ("latar", "pinfetch", "spotify-panel", "nonton", "web", "wa"):
            self.assertTrue(os.access(self.bin / name, os.X_OK), name)
        self.assertEqual(rc.stat().st_mode & 0o777, 0o600)
        self.assertEqual(rc.read_text().count("test_local"), 1)
        self.assertIn("test_local", next(self.home.glob(".local/state/backup/*/.zshrc")).read_text())
        if shutil.which("zsh", path=self.env["PATH"]):
            subprocess.run(["zsh", "-fc",
                            'source "$HOME/.zshrc"; whence -p pinfetch nonton web wa; whence fv'],
                           env=self.env, check=True, stdout=subprocess.PIPE)
        for name in ("wa", "web", "nonton"):
            subprocess.run([self.bin / name, "--help"], env=self.env, check=True,
                           stdout=subprocess.PIPE)
        if platform.system() == "Linux" and platform.machine() == "x86_64":
            for name, expected in (("wa", "sendrs"), ("web", "textsurfer")):
                if name == "web" and not (self.home / ".local/share/jelajah/textsurfer").exists():
                    continue  # Older glibc needs a source build.
                version = subprocess.check_output([self.bin / name, "--version"], env=self.env)
                self.assertIn(expected, version.decode().lower())

        # A second install must keep a customized theme, account settings and session.
        latar = self.home / ".config/ghostty/auto/latar.ghostty"
        conf = self.home / ".local/share/wa-native/profile/senders/config.toml"
        cache = conf.with_name("wp_cache.json")
        self.assertTrue(conf.is_file())
        self.assertFalse(cache.exists())
        for path in (latar, conf, cache):
            path.write_text("# keep me\n")
        changed = self.bin / "nonton"
        changed.write_text("original script\n")
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout)
        for path in (latar, conf, cache):
            self.assertEqual(path.read_text(), "# keep me\n")
        self.assertEqual(changed.read_bytes(), (ROOT / "apps/nonton/nonton").read_bytes())
        self.assertEqual(next(self.home.glob(".local/state/backup/*/.local/bin/nonton")).read_text(),
                         "original script\n")
        self.assertEqual(rc.read_text().count("# >>> kitty-pinfetch >>>"), 1)
        self.assertEqual(rc.read_text().count('bin/pinfetch" ghostty'), 1)
        self.assertEqual(len(list(self.home.glob(".local/state/backup/*"))), 2)

    def test_only_terminal(self):
        result = self.install("--only", "terminal")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((self.home / ".config/pinfetch/city.zsh").exists())
        self.assertFalse((self.home / ".config/pinfetch/cuaca.json").exists())
        self.assertFalse((self.bin / "wa").exists())
        self.assertEqual((self.home / ".config/ghostty/auto/latar.ghostty").read_bytes(),
                         (ROOT / "ghostty/auto/latar.ghostty").read_bytes())
        self.assertFalse((self.home / ".local/share/jelajah").exists())

    def test_shortcut_guide(self):
        result = self.install("--only", "terminal")
        self.assertEqual(result.returncode, 0, result.stdout)
        config = self.home / ".config/pinfetch"
        self.assertIn("pintasan.tmux.conf", (config / "ghostty.tmux.conf").read_text())
        keys = (config / "pintasan.tmux.conf").read_text()
        for binding in ("-n F1 display-popup", "h display-popup", "F1 send-keys F1"):
            self.assertIn(binding, keys)

        def lookup(*words):
            return subprocess.check_output([self.bin / "pintasan", "--list", *words],
                                           env=self.env, text=True)
        rows = lookup().splitlines()
        self.assertEqual({line.split()[0] for line in rows},
                         {"Panel", "Kota", "Sonora", "Nonton", "Web", "Firefox",
                          "WhatsApp", "tmux", "Ghostty"})
        self.assertIn("Ctrl+B → e", lookup("EMOJI", "whatsapp"))
        self.assertIn("subtitle", lookup("nonton", "subtitle"))
        self.assertIn("QR", lookup("qr"))
        self.assertEqual(lookup("tidak-ada-tombol-ini"), "")
