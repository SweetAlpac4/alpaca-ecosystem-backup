"""Exercise the GNOME setting in a temporary keyfile, outside the desktop session."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("gsettings"), "GSettings required")
class SearchTest(unittest.TestCase):
    def test_preserves_other_providers(self):
        script = Path(__file__).resolve().parents[1] / "config/gnome-software-search.py"
        schema = "org.gnome.desktop.search-providers"
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=tmp, GSETTINGS_BACKEND="keyfile")

            def run(*cmd):
                return subprocess.check_output(cmd, text=True, env=env).strip()

            if schema not in run("gsettings", "list-schemas").splitlines():
                self.skipTest("GNOME search schema unavailable")
            other = "['example.desktop']"
            run("gsettings", "set", schema, "disabled", other)
            run(script, "disable")
            run(script, "disable")
            self.assertEqual(run("gsettings", "get", schema, "disabled"),
                             "['example.desktop', 'org.gnome.Software.desktop']")
            run(script, "enable")
            self.assertEqual(run("gsettings", "get", schema, "disabled"), other)
