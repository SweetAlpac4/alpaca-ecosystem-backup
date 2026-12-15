#!/usr/bin/env python3
"""Restore Jelajah's launchers offline and optionally build or install the engines."""

import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
UPSTREAM = "https://github.com/srad/TextSurfer.git"
REVISION = (ROOT / "revision").read_text().strip()
BINARY_SHA256 = "9e436f6590fbe81fd4299b466360de2174b4468289f68ee7484a79bb4e82953c"
FILES = ("web", "browser.cjs", "decode.py", "package.json", "package-lock.json",
         "revision", "textsurfer.patch")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Restore:
    def __init__(self, home):
        self.home = home.expanduser().resolve()
        self.base = self.home / ".local/share/jelajah"
        self.backup = None
        self.env = dict(os.environ, HOME=str(self.home))
        if self.home != Path.home().resolve():
            self.env["PLAYWRIGHT_BROWSERS_PATH"] = str(self.home / ".cache/ms-playwright")
            self.env["npm_config_cache"] = str(self.home / ".npm")
            self.env["CARGO_HOME"] = str(self.home / ".cargo")

    def mkdir(self, directory):
        if not directory.resolve().is_relative_to(self.home):
            raise ValueError(f"Tujuan di luar home: {directory}")
        directory.mkdir(exist_ok=True, parents=True)

    def save(self, target):
        if self.backup is None:
            state = self.home / ".local/state/backup"
            self.mkdir(state)
            self.backup = Path(tempfile.mkdtemp(prefix="before-restore-web-", dir=state))
            print(f"Salinan berkas web lama di {self.backup}", flush=True)
        saved = self.backup / target.relative_to(self.home)
        saved.parent.mkdir(exist_ok=True, parents=True)
        if target.is_symlink():
            saved.symlink_to(os.readlink(target))
        elif target.is_dir():
            shutil.copytree(target, saved, symlinks=True)
        else:
            shutil.copy2(target, saved)

    def put(self, source, target, mode=0o644, link=False):
        self.mkdir(target.parent)
        if link and target.is_symlink() and target.resolve() == source:
            return
        if not link and not target.is_symlink() and target.is_file():
            if (mode != 0o755 or os.access(target, os.X_OK)) and sha256(target) == sha256(source):
                return
        if target.is_symlink() or target.exists():
            if not (target.is_symlink() or target.is_file()):
                raise ValueError(f"Tujuan bukan berkas: {target}")
            self.save(target)
        with tempfile.TemporaryDirectory(dir=target.parent) as staging:
            new = Path(staging) / target.name
            if link:
                new.symlink_to(os.path.relpath(source, target.parent))
            else:
                shutil.copyfile(source, new)
                new.chmod(mode)
            os.replace(new, target)

    def offline(self):
        for name in FILES:
            mode = 0o755 if name in ("web", "browser.cjs") else 0o644
            self.put(ROOT / name, self.base / name, mode)
        self.put(self.base / "web", self.home / ".local/bin/web", link=True)

    def bundle(self):
        target = self.base / "textsurfer"
        if target.is_file() and not target.is_symlink() and os.access(target, os.X_OK):
            # Keep locally built variants. Only probe executables with the known hash.
            if sha256(target) != BINARY_SHA256:
                print("Mempertahankan TextSurfer lokal. Gunakan --build untuk menggantinya.")
                return True
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            return False
        with tempfile.TemporaryDirectory(dir=self.base) as staging:
            binary = Path(staging) / "textsurfer"
            with lzma.open(ROOT / "textsurfer-linux-x86_64.xz") as archive, binary.open("wb") as out:
                shutil.copyfileobj(archive, out)
            if sha256(binary) != BINARY_SHA256:
                raise ValueError("Checksum TextSurfer tidak cocok.")
            binary.chmod(0o755)
            try:
                subprocess.run([binary, "--version"], check=True, capture_output=True)
            except (OSError, subprocess.CalledProcessError):
                return False
            self.put(binary, target, 0o755)
            return True

    def build(self):
        target = self.base / "textsurfer"
        for tool in ("git", "cargo", "rustc", "cc"):
            if not shutil.which(tool):
                raise ValueError(f"Pasang {tool} untuk membangun TextSurfer. Lihat apps/web/README.md.")
        with tempfile.TemporaryDirectory(dir=self.base) as staging:
            src = Path(staging)
            env = dict(self.env, CARGO_TARGET_DIR=str(src / "target"),
                       CARGO_PROFILE_RELEASE_OPT_LEVEL="1", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="64",
                       CARGO_PROFILE_RELEASE_STRIP="debuginfo")

            def run(*args):
                subprocess.run(args, cwd=src, env=env, check=True)

            run("git", "init", "-q")
            run("git", "fetch", "--depth=1", UPSTREAM, REVISION)
            run("git", "checkout", "-q", "--detach", REVISION)
            run("git", "apply", "--whitespace=error", ROOT / "textsurfer.patch")
            run("nice", "-n", "15", "cargo", "build", "--locked", "--release",
                "--no-default-features", "--jobs", "1")
            built = src / "target/release/textsurfer"
            run(built, "--version")
            self.put(built, target, 0o755)

    def full(self):
        for tool in ("node", "npm"):
            if not shutil.which(tool):
                raise ValueError("Pasang Node.js 20+ dan npm untuk web --full.")
        modules = self.base / "node_modules"
        self.mkdir(modules)
        target = modules / "playwright-core"
        if target.is_symlink():
            raise ValueError(f"Periksa symlink paket sebelum instalasi: {target}")
        version = json.loads((ROOT / "package.json").read_text())["dependencies"]["playwright-core"]
        package = target / "package.json"
        if not (package.is_file() and (target / "cli.js").is_file()
                and json.loads(package.read_text()).get("version") == version):
            with tempfile.TemporaryDirectory(dir=self.base) as staging:
                for name in ("package.json", "package-lock.json"):
                    shutil.copyfile(ROOT / name, Path(staging) / name)
                subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
                               cwd=staging, env=self.env, check=True)
                if target.exists():
                    self.save(target)
                    target.rename(Path(staging) / "previous-playwright")
                (Path(staging) / "node_modules/playwright-core").rename(target)
        subprocess.run(["node", target / "cli.js", "install", "firefox"], cwd=self.base,
                       env=dict(self.env, PLAYWRIGHT_SKIP_BROWSER_GC="1"), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--install-deps", action="store_true", help="Install both browser engines")
    parser.add_argument("--build", action="store_true", help="Rebuild TextSurfer from pinned source")
    parser.add_argument("--full", action="store_true", help="Install Playwright Firefox only")
    args = parser.parse_args()
    restore = Restore(args.home)
    restore.offline()
    if args.build:
        restore.build()
    elif not restore.bundle():
        if args.install_deps:
            restore.build()
        else:
            print("Paket TextSurfer tidak cocok. Jalankan python3 apps/web/install.py --build")
    if args.install_deps or args.full:
        restore.full()
    if not (restore.base / "node_modules/playwright-core/cli.js").is_file():
        print("Untuk web --full, jalankan python3 apps/web/install.py --full")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, lzma.LZMAError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Restore web gagal: {error}")
