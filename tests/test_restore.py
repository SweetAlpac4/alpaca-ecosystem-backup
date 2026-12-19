"""Exercise the checkout as a new laptop without network or personal accounts."""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home uji"
        self.home.mkdir()
        self.bin = self.home / ".local/bin"
        self.env = {"HOME": str(self.home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}

    def install(self, *args, answers=""):
        return subprocess.run(
            [sys.executable, "-B", ROOT / "restore.py", "--home", self.home, *args],
            cwd=self.home.parent, env=self.env, text=True, input=answers, check=False,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    def test_alpaca_git_bridge(self):
        feed = self.bin / "alpaca-feed"
        hub = self.bin / "alpaca-git"
        result = self.install("--only", "alpaca-git", "--alpaca-git-rev", "v1.2")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(feed.read_bytes(), hub.read_bytes())
        self.assertIn("REVISION = 'v1.2'", hub.read_text())
        self.assertTrue(os.access(hub, os.X_OK))
        feed.write_text("existing release")
        result = self.install("--only", "alpaca-feed", "--alpaca-git-rev", "main")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("REVISION = 'main'", hub.read_text())
        self.assertEqual(feed.read_text(), "existing release")
        self.assertFalse((self.home / ".local/share/alpaca-feed").exists())
        result = self.install("--only", "alpaca-git", "--alpaca-git-rev", "../unsafe")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REVISION = 'main'", hub.read_text())

    def test_repeat_restore(self):
        rc = self.home / ".zshrc"
        rc.write_text("alias test_local='true'\n")
        rc.chmod(0o600)
        result = self.install("--all")
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in ("catur", "kota", "latar", "pinfetch", "spotify-panel", "nonton", "web", "wa", "ramtop"):
            self.assertTrue(os.access(self.bin / name, os.X_OK), name)
        self.assertTrue((self.home / ".local/share/codex-mayrell/patches/0.177.4.patch").is_file())
        self.assertEqual(rc.stat().st_mode & 0o777, 0o600)
        self.assertEqual(rc.read_text().count("test_local"), 1)
        self.assertIn("test_local", next(self.home.glob(".local/state/backup/*/.zshrc")).read_text())
        if shutil.which("zsh", path=self.env["PATH"]):
            subprocess.run(["zsh", "-fc",
                            'source "$HOME/.zshrc"; whence -p pinfetch nonton web wa; whence fv'],
                           env=self.env, check=True, stdout=subprocess.PIPE)
        for name in ("wa", "web", "nonton", "catur"):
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
        result = self.install("--all")
        self.assertEqual(result.returncode, 0, result.stdout)
        for path in (latar, conf, cache):
            self.assertEqual(path.read_text(), "# keep me\n")
        self.assertEqual(changed.read_bytes(), (ROOT / "apps/nonton/nonton").read_bytes())
        self.assertEqual(next(self.home.glob(".local/state/backup/*/.local/bin/nonton")).read_text(),
                         "original script\n")
        self.assertEqual(rc.read_text().count("# >>> kitty-pinfetch >>>"), 1)
        self.assertEqual(rc.read_text().count('bin/pinfetch" ghostty'), 1)
        self.assertEqual(len(list(self.home.glob(".local/state/backup/*"))), 2)

    def test_ladybird(self):
        result = self.install("--only", "ladybird")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(os.access(self.bin / "ladybird-rose", os.X_OK))
        self.assertFalse((self.home / ".config/Ladybird").exists())
        self.assertFalse((self.home / ".config/ghostty").exists())
        self.assertTrue((self.home / ".config/systemd/user/ladybird-tab.socket").is_file())
        kit = self.home / ".local/share/ladybird-rose"
        cfg = self.home / ".config/Ladybird/Profiles/default/Settings.json"
        cfg.parent.mkdir(parents=True)
        original = {"newTabPageURL": "about:newtab", "appearance": {"colorTheme": "harbor"},
                    "tabs": {"discardHiddenTabsAfterMinutes": 120, "verticalTabsEnabled": True}}
        cfg.write_text(json.dumps(original))

        def run(action):
            subprocess.run([sys.executable, "-B", kit / "sync.py", action], check=True,
                           env=dict(self.env, XDG_RUNTIME_DIR=str(self.home / "runtime")))

        run("apply")
        settings = json.loads(cfg.read_text())
        self.assertEqual(settings["newTabPageURL"], "http://127.0.0.1:27461/")
        self.assertEqual(settings["appearance"]["colorTheme"], "lavender")
        self.assertEqual(settings["tabs"]["discardHiddenTabsAfterMinutes"], 30)
        self.assertIn("data:image/png;base64,", (kit / "tab.html").read_text())
        theme = self.home / ".config/ghostty/auto"
        theme.mkdir(parents=True)
        (theme / "theme.ghostty").write_text("theme = Rose Pine Mist")
        (theme / "latar.ghostty").write_text("custom-shader = ../motif/kontur.glsl")
        run("render")
        self.assertIn("url(kontur-mist.png)", (kit / "index.html").read_text())
        self.assertEqual(json.loads(cfg.read_text()), settings)
        run("rollback")
        self.assertEqual(json.loads(cfg.read_text()), original)

    def test_ladybird_controls(self):
        result = self.install("--only", "ladybird")
        self.assertEqual(result.returncode, 0, result.stdout)
        command = self.bin / "ladybird-controls"
        kit = self.home / ".local/share/ladybird-rose/controls"
        plugin = kit / "plugins/generic/librosecontrols.so"
        for path in (command, kit / "run", kit / "build.sh"):
            self.assertTrue(os.access(path, os.X_OK))
        for source in ("controls.cpp", "sleep.h", "pressure.h"):
            self.assertEqual((kit / source).read_bytes(),
                             (ROOT / "apps/ladybird/controls" / source).read_bytes())
        self.assertTrue((kit / "controls.json").is_file())
        if platform.machine() == "x86_64":
            self.assertEqual(plugin.read_bytes()[:4], b"\x7fELF")
        launcher = self.bin / "ladybird"
        self.assertFalse(launcher.exists())
        desktop = "org.ladybird.Ladybird.desktop"
        if plugin.exists() and (Path("/usr/share/applications") / desktop).exists():
            menu = self.home / ".local/share/applications" / desktop
            subprocess.run([command, "apply"], env=self.env, check=True)
            self.assertEqual(launcher.resolve(), kit / "run")
            self.assertIn(str(launcher), menu.read_text())
            self.assertIn("--private", menu.read_text())
            subprocess.run([command, "rollback"], env=self.env, check=True)
            self.assertFalse(launcher.is_symlink())
            self.assertFalse(menu.is_symlink())
        launcher.write_text("keep")
        subprocess.run([command, "rollback"], env=self.env, check=True)
        self.assertEqual(launcher.read_text(), "keep")

    @unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64")
    def test_ladybird_ramtop(self):
        result = self.install("--only", "ramtop", "ladybird")
        self.assertEqual(result.returncode, 0, result.stdout)
        command = self.bin / "ramtop"
        for flag in ("--ladybird", "--alpacagpt"):
            report = subprocess.check_output([command, flag], env=self.env, text=True, timeout=5)
            self.assertRegex(report.strip(), r"^\d+(,\d+)? [MG]iB · \d+ proses$")
        plugin = self.home / ".local/share/ladybird-rose/controls/plugins/generic/librosecontrols.so"
        self.assertEqual(plugin.read_bytes(), (ROOT / "apps/ladybird/controls/plugins/generic/librosecontrols.so").read_bytes())
        plugin.write_bytes(b"local build")
        result = self.install("--only", "ladybird")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(plugin.read_bytes(), b"local build")

    def test_only_mayrell(self):
        result = self.install("--only", "mayrell")
        self.assertEqual(result.returncode, 0, result.stdout)
        kit = self.home / ".local/share/codex-mayrell"
        self.assertTrue(os.access(kit / "launch", os.X_OK))
        self.assertTrue(os.access(kit / "rollback", os.X_OK))
        subprocess.run(["sha256sum", "-c", "tests/assets.sha256"], cwd=kit,
                       check=True, stdout=subprocess.PIPE)
        self.assertTrue((kit / "patches/0.177.4.patch").is_file())
        for path in (self.bin, self.home / ".zshrc", self.home / ".codex", kit / "backup", kit / "active"):
            self.assertFalse(path.exists(), path)

        # Restoring the kit again must leave local build state in place.
        (kit / "releases").mkdir()
        (kit / "releases/build-marker").write_text("preserve")
        (kit / "assets/tui.toml").write_text("local theme")
        result = self.install("--only", "mayrell")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((kit / "releases/build-marker").read_text(), "preserve")
        saved = next(self.home.glob(".local/state/backup/*/.local/share/codex-mayrell/assets/tui.toml"))
        self.assertEqual(saved.read_text(), "local theme")
        self.assertEqual((kit / "assets/tui.toml").read_bytes(),
                         (ROOT / "apps/mayrell/assets/tui.toml").read_bytes())

    def test_mayrell_activation_and_rollback(self):
        import hashlib
        import tomllib

        result = self.install("--only", "mayrell")
        self.assertEqual(result.returncode, 0, result.stdout)
        kit = self.home / ".local/share/codex-mayrell"
        profile = self.home / ".codex"
        stock = profile / "packages/standalone/current/bin/codex"
        patched = kit / "active/bin/codex"
        for binary, label in ((stock, "stock"), (patched, "patched")):
            binary.parent.mkdir(parents=True)
            binary.write_text(f"#!/bin/sh\necho {label}\n")
            binary.chmod(0o755)
        self.bin.mkdir(parents=True)
        codex = self.bin / "codex"
        codex.symlink_to(stock)
        (kit / "active/upstream").write_text(f"{stock}\n")
        (kit / "active/tested.sha256").write_text(hashlib.sha256(patched.read_bytes()).hexdigest())
        (profile / "auth.json").write_text("fixture")
        other_profile = self.home / ".codex-plus"
        other_profile.mkdir()
        existing_config = other_profile / "config.toml"
        existing_config.write_text('model = "existing"')

        subprocess.run([sys.executable, kit / "scripts/manage.py", "install"], env=self.env, check=True,
                       stdout=subprocess.PIPE)
        config = profile / "config.toml"
        self.assertEqual(tomllib.loads(config.read_text())["tui"]["theme"], "mayrell")
        self.assertEqual(codex.resolve(), kit / "launch")
        self.assertEqual(subprocess.check_output([codex, "app-server"], env=self.env, text=True), "stock\n")
        if shutil.which("script", path=self.env["PATH"]):
            import shlex

            cmd = ["script", "-qec", shlex.quote(str(codex)), "/dev/null"]
            self.assertEqual(subprocess.check_output(cmd, env=self.env, text=True).strip(), "patched")
            (kit / "active/upstream").write_text("moved")
            self.assertEqual(subprocess.check_output(cmd, env=self.env, text=True).strip(), "stock")
        with existing_config.open("a") as file:
            file.write('theme_extra = "local"\n')
        subprocess.run([kit / "rollback"], env=self.env, check=True, stdout=subprocess.PIPE)
        self.assertEqual(codex.readlink(), stock)
        self.assertFalse(config.exists())
        self.assertFalse((profile / "pets/mayrell").is_symlink())
        self.assertEqual((profile / "auth.json").read_text(), "fixture")
        self.assertEqual(tomllib.loads(existing_config.read_text()),
                         {"model": "existing", "tui": {"theme_extra": "local"}})

    def test_only_terminal(self):
        result = self.install("--only", "terminal")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((self.home / ".config/pinfetch/city.zsh").exists())
        self.assertFalse((self.home / ".config/pinfetch/cuaca.json").exists())
        self.assertFalse((self.bin / "wa").exists())
        self.assertEqual((self.home / ".config/ghostty/auto/latar.ghostty").read_bytes(),
                         (ROOT / "terminal/ghostty/config/auto/latar.ghostty").read_bytes())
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
        self.assertEqual({line[:12].strip() for line in rows},
                         {"Panel", "Catur", "Kota", "Sonora", "Nonton", "Web", "Firefox",
                          "WhatsApp", "tmux", "Ghostty", "Ramtop", "Alpaca Git", "Alpaca Feed"})
        self.assertIn("buka LazyGit", lookup("alpaca git", "lazygit"))
        self.assertIn("Segarkan feed aktif atau semua feed", lookup("alpaca feed", "segarkan"))
        self.assertIn("Ctrl+Alt+M", lookup("ramtop"))
        help_text = subprocess.check_output([self.bin / "pinfetch", "help"], env=self.env, text=True)
        self.assertIn("Ctrl+Alt+M", help_text)
        self.assertIn("Ctrl+B → e", lookup("EMOJI", "whatsapp"))
        self.assertIn("subtitle", lookup("nonton", "subtitle"))
        self.assertIn("QR", lookup("qr"))
        self.assertEqual(lookup("tidak-ada-tombol-ini"), "")

    def test_preview_and_listing_do_not_install(self):
        for args in ((), ("--list",), ("--dry-run", "--only", "catur", "web")):
            result = self.install(*args)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("catur", result.stdout)
            self.assertEqual(list(self.home.iterdir()), [])

    def test_picker_checks_whole_selection_and_requires_confirmation(self):
        for answers in ("", "\n", "semua\n", "2 4\nn\n", "1 typo\n\n", "0 12\n\n"):
            result = self.install("--pick", answers=answers)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(list(self.home.iterdir()), [])
        preview = self.install("--pick", "--dry-run", answers="terminal web\n")
        self.assertEqual(preview.returncode, 0, preview.stdout)
        self.assertIn("--only ghostty pinfetch kota sonora pintasan web", preview.stdout)
        self.assertNotIn("Pasang pilihan ini?", preview.stdout)
        self.assertEqual(list(self.home.iterdir()), [])
        result = self.install("--pick", answers="typo\n3, 5 mayrell 3\nya\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("--only kota pintasan mayrell", result.stdout)
        self.assertEqual({p.name for p in self.bin.iterdir()}, {"kota", "pintasan"})
        self.assertTrue((self.home / ".local/share/codex-mayrell/launch").exists())
        self.assertFalse((self.home / ".zshrc").exists())

    def test_excluded_modules_are_untouched(self):
        for options in (("--exclude", "wa"), ("--only", "terminal", "--exclude", "terminal"),
                        ("--all", "--exclude", "unknown")):
            result = self.install(*options)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertEqual(list(self.home.iterdir()), [])
        keep = [self.home / ".zshrc", self.bin / "spotify-panel",
                self.home / ".config/pinfetch/sonora_ui.py",
                self.home / ".config/pinfetch/config", self.bin / "web"]
        for path in keep:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("unchanged")
        result = self.install("--all", "--exclude", "apps", "sonora", "pinfetch")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual({p.name for p in self.bin.iterdir()},
                         {"latar", "kota", "pintasan", "spotify-panel", "web"})
        for path in keep:
            self.assertEqual(path.read_text(), "unchanged")
        self.assertFalse((self.home / ".local/share").exists())
        self.assertFalse((self.home / ".local/state").exists())

    def test_panel_runtime_update_preserves_desktop_and_shell(self):
        result = self.install("--only", "pinfetch", "sonora")
        self.assertEqual(result.returncode, 0, result.stdout)
        config = self.home / ".config/pinfetch"
        runtime = self.home / ".local/share/kitty-pinfetch"
        protected = [self.home / ".zshrc", config / "ghostty.tmux.conf",
                     config / "sonora.tmux.conf", config / "images/ayame.gif",
                     config / "config", config / "boxes.conf", runtime / "assets/sample.gif"]
        programs = [self.bin / "pinfetch", self.bin / "spotify-panel", config / "sonora_local.py",
                    runtime / "pinfetch/gif_cache.py"]
        logo = self.home / ".local/share/icons/alpacasonora.png"
        desktop = self.home / ".local/share/applications/alpacasonora.desktop"
        self.assertIn(f"Icon={logo}", desktop.read_text())
        self.assertIn('NoDisplay=true', desktop.read_text())
        artwork = logo.read_bytes()
        logo.unlink()
        original = [p.read_bytes() for p in programs]
        for path in protected + programs:
            path.write_bytes(b"custom")
        result = self.install("--only", "pinfetch", "sonora", "--runtime-only")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(all(p.read_bytes() == b"custom" for p in protected))
        self.assertEqual([p.read_bytes() for p in programs], original)
        self.assertEqual(logo.read_bytes(), artwork)
        logo.write_bytes(b"custom")
        self.assertEqual(self.install("--only", "sonora", "--runtime-only").returncode, 0)
        self.assertEqual(logo.read_bytes(), b"custom")
        self.assertNotEqual(self.install("--only", "ghostty", "--runtime-only").returncode, 0)

    def test_pinfetch_update_keeps_preferences_and_other_launchers(self):
        result = self.install("--only", "pinfetch", "kota")
        self.assertEqual(result.returncode, 0, result.stdout)
        config = self.home / ".config/pinfetch/config"
        boxes = config.with_name("boxes.conf")
        config.write_text("cat = no\nnote_text = keep this\n")
        boxes.write_text("[Local]\ntext = this too\n")
        launcher = self.bin / "pinfetch"
        launcher.unlink()
        launcher.symlink_to("kota")
        other = (self.bin / "kota").read_bytes()
        result = self.install("--only", "pinfetch")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(config.read_text(), "cat = no\nnote_text = keep this\n")
        self.assertEqual(boxes.read_text(), "[Local]\ntext = this too\n")
        self.assertEqual((self.bin / "kota").read_bytes(), other)
        self.assertFalse(launcher.is_symlink())
        saved = next(self.home.glob(".local/state/backup/*/.local/bin/pinfetch"))
        self.assertEqual(saved.readlink(), Path("kota"))

    def test_independent_modules(self):
        for name, command in (("kota", "kota"), ("ghostty", "latar"),
                              ("sonora", "spotify-panel"), ("pintasan", "pintasan"),
                              ("pinfetch", "pinfetch"), ("ramtop", "ramtop")):
            with self.subTest(name=name):
                home = self.home / name
                result = self.install("--only", name, "--home", home)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual([f.name for f in (home / ".local/bin").iterdir()], [command])
                self.assertEqual((home / ".zshrc").exists(), name == "pinfetch")
                self.assertEqual((home / ".config/ghostty").exists(), name == "ghostty")
                self.assertEqual((home / ".config/pinfetch/city.py").exists(), name == "kota")
                self.assertEqual((home / ".config/pinfetch/sonora_nap.py").exists(), name == "sonora")
                self.assertEqual((home / ".local/share/kitty-pinfetch/pinfetch/calico.py").exists(),
                                 name == "pinfetch")

    def test_independent_applications(self):
        for name, directory in (("catur", "catur"), ("nonton", "nonton"),
                                ("wa", "wa-native"), ("web", "jelajah")):
            with self.subTest(name=name):
                home = self.home / name
                result = self.install("--only", name, "--home", home)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual([p.name for p in (home / ".local/bin").iterdir()], [name])
                self.assertEqual([p.name for p in (home / ".local/share").iterdir()], [directory])
                self.assertFalse((home / ".config/pinfetch").exists())
                self.assertFalse((home / ".zshrc").exists())

    def test_select_several_and_preserve_chess_profile(self):
        result = self.install("--only", "catur", "pintasan", "--only", "kota")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertEqual({f.name for f in self.bin.iterdir()}, {"catur", "pintasan", "kota"})
        bots = subprocess.check_output([self.bin / "catur", "bot", "--list"], env=self.env)
        for name in ("stockfish", "glaurung", "toga", "ethereal"):
            self.assertIn(name.encode(), bots)
            self.assertTrue(os.access(self.home / ".local/share/catur/bot" / name, os.X_OK))
        profile = self.home / ".config/chess-tui"
        self.assertEqual({f.name for f in profile.iterdir()}, {"config.toml", "skins.json"})
        for filename in ("config.toml", "skins.json", "resume_bot.json"):
            (profile / filename).write_text("preserve")
        result = self.install("--only", "catur")
        self.assertEqual(result.returncode, 0, result.stdout)
        for path in profile.iterdir():
            self.assertEqual(path.read_text(), "preserve")
        self.assertFalse((self.home / ".local/state/backup").exists())
