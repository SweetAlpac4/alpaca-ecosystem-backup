"""Terminal identity and the Rosé Pine Shell row."""

import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1] / "terminal/pinfetch"
sys.path.insert(0, str(ROOT / "runtime"))
from pinfetch import layout, terminal


class TerminalTests(unittest.TestCase):
    def test_environment_fallbacks(self):
        cases = [
            ({"TERM_PROGRAM": "ghostty", "ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}, "Alpaca Terminal"),
            ({"TERM_PROGRAM": "ghostty", "ALPACA_TERMINAL_VERSION": "1.2.3-dev+abc"}, "Alpaca Terminal"),
            ({"TERM_PROGRAM": "ghostty", "ALPACA_TERMINAL_VERSION": "old"}, "Ghostty"),
            ({"TERM": "xterm-ghostty"}, "Ghostty"),
            ({"TERM": "xterm-kitty", "ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}, "Kitty"),
            ({"TERM_PROGRAM": "WezTerm"}, "WezTerm"),
            ({"TERM_PROGRAM": "Alacritty", "ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}, "Alacritty"),
            ({"TERM_PROGRAM": "other-terminal"}, "other-terminal"),
            ({"TERM": "xterm-256color"}, ""),
        ]
        for env, expected in cases:
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True), \
                    patch.object(terminal, "_process_terminal", return_value=""):
                self.assertEqual(terminal.display_name(), expected)

    def test_native_process_overrides_inherited_marker(self):
        with patch.dict(os.environ, {"ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}, clear=True), \
                patch.object(terminal, "_process_terminal", return_value="Ghostty"):
            self.assertEqual(terminal.display_name(), "Ghostty")

    def test_tmux_follows_latest_client_on_same_pane(self):
        env = {"TMUX": "/tmp/socket,123,0", "TMUX_PANE": "%7", "TERM_PROGRAM": "tmux",
               "PINFETCH_GHOSTTY": "1", "ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(terminal.ghostty, "_tmux") as tmux, \
                patch.object(terminal, "_process_terminal") as process:
            process.side_effect = {15: "Alpaca Terminal", 16: "Ghostty", 17: "XTerm"}.get
            for pid, expected in [(15, "Alpaca Terminal"), (16, "Ghostty"), (17, "XTerm")]:
                tmux.return_value = f"100|15|xterm-ghostty|\n101|{pid}|xterm-256color|"
                self.assertEqual(terminal.display_name(), expected)
                self.assertEqual(tmux.call_args.args[:3], ("list-clients", "-t", "%7"))

            tmux.return_value = "101|18|xterm-kitty|"
            self.assertEqual(terminal.display_name(), "Kitty")
            tmux.return_value = "101|18|xterm-ghostty|"
            self.assertEqual(terminal.display_name(), "Alpaca Terminal")
            tmux.return_value = ""
            self.assertEqual(terminal.display_name(), "Alpaca Terminal")

    def test_rose_shell_row_fits_standard_width(self):
        env = {"SHELL": "/bin/zsh", "TERM_PROGRAM": "ghostty", "ALPACA_TERMINAL_VERSION": "0.1.0-alpha.1"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(terminal, "_process_terminal", return_value=""):
            rose = runpy.run_path(str(ROOT / "config/rose.py"))
            with patch.dict(rose["render"].__globals__, {"read_system": lambda: {}}):
                text = "\n".join(layout.ANSI.sub("", row) for row in rose["render"](90, ""))
        self.assertIn("zsh · Alpaca Terminal", text)


if __name__ == "__main__":
    unittest.main()
