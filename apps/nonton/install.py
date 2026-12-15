#!/usr/bin/python3
"""Pulihkan nonton. Pengambilan mpv bersifat opsional dan tanpa sudo."""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().with_name("nonton")
BUNDLE = SOURCE.with_name("ubuntu-26.04-amd64")


def directory(home, relative):
    path = (home / relative).resolve()
    if home not in path.parents:
        raise SystemExit(f"Tujuan di luar direktori pengguna: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def install_launcher(home):
    dest = directory(home, ".local/bin") / "nonton"
    if dest.exists() or dest.is_symlink():
        if not dest.is_symlink() and dest.is_file():
            if dest.read_bytes() == SOURCE.read_bytes() and os.access(dest, os.X_OK):
                return
        elif not dest.is_symlink():
            raise SystemExit(f"Tujuan bukan berkas: {dest}")
        base = directory(home, ".local/state/backup")
        backup = Path(tempfile.mkdtemp(prefix="before-restore-nonton-", dir=base))
        saved = backup / ".local/bin/nonton"
        saved.parent.mkdir(parents=True)
        shutil.copy2(dest, saved, follow_symlinks=False)
        print(f"Salinan peluncur lama di {saved}")
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        staged = Path(work) / "nonton"
        shutil.copyfile(SOURCE, staged)
        staged.chmod(0o755)
        os.replace(staged, dest)


def local_packages():
    try:
        distro = platform.freedesktop_os_release()
    except (AttributeError, OSError):
        return []
    if (distro.get("ID"), distro.get("VERSION_ID"), platform.machine()) != ("ubuntu", "26.04", "x86_64"):
        return []
    packages = []
    for line in (BUNDLE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        path = BUNDLE / name
        if path.name != name or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Checksum paket tidak sesuai: {name}")
        packages.append(path)
    return packages


def download_packages(work):
    # APT chooses versions and only downloads packages the current machine lacks.
    env = dict(os.environ, LC_ALL="C")
    plan = subprocess.check_output(
        ["apt-get", "-s", "--no-remove", "--no-install-recommends", "install", "mpv"],
        env=env, text=True,
    )
    packages = re.findall(r"^Inst ([\w.+:-]+) (?:\[[^\]]+\] )?\((\S+)", plan, re.M)
    if not any(name.split(":")[0] == "mpv" for name, _ in packages):
        raise SystemExit("Versi mpv di sistem belum mendukung keluaran Kitty. Coba paket mpv yang lebih baru.")
    specs = [f"{name}={version}" for name, version in packages]
    subprocess.run(["apt-get", "download", *specs], cwd=work, env=env, check=True)
    return sorted(work.glob("*.deb"))


def install_player(home, online):
    find_player = runpy.run_path(str(SOURCE))["find_player"]
    base = directory(home, ".local/share/nonton")
    root = base / "usr"
    player = find_player(root=root)
    if player:
        print(f"mpv siap di {player[0]}")
        return
    if root.exists() or root.is_symlink():
        raise RuntimeError(f"mpv di {root} belum cocok. Isinya tetap utuh. Pasang mpv dengan dukungan Kitty di PATH.")
    if not shutil.which("dpkg-deb"):
        raise RuntimeError("Pasang mpv dengan dukungan Kitty lewat pengelola paket distribusimu.")

    for download in ([False, True] if online and shutil.which("apt-get") else [False]):
        with tempfile.TemporaryDirectory(dir=base) as temp:
            work = Path(temp)
            packages = download_packages(work) if download else local_packages()
            if not packages:
                continue
            stage = work / "runtime"
            for package in packages:
                subprocess.run(["dpkg-deb", "-x", package, stage], check=True)
            if find_player(root=stage / "usr", system=False):
                (stage / "usr").rename(root)
                print(f"mpv lokal siap di {root / 'bin/mpv'}")
                return
    raise RuntimeError("Pasang mpv dengan dukungan Kitty di PATH atau jalankan ulang dengan --install-deps di Ubuntu/Debian.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(), help="Direktori pengguna tujuan")
    parser.add_argument("--install-deps", action="store_true", help="Periksa mpv dan unduh paket APT jika perlu")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    install_launcher(home)
    try:
        install_player(home, args.install_deps)
    except RuntimeError as message:
        if args.install_deps:
            raise SystemExit(str(message)) from message
        print(f"Peluncur nonton siap. {message}")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Gagal menyiapkan mpv lewat {exc.cmd[0]}. Periksa paket APT.") from exc


if __name__ == "__main__":
    main()
