#!/usr/bin/env python3
"""Pulihkan perintah wa dan pemilih emoji tanpa menyalin sesi WhatsApp."""

import argparse
import hashlib
import lzma
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
BASE = Path(".local/share/wa-native")
RELEASE = "send-rs-0.12.0-Linux-X64"
BINARY = f"{RELEASE}/send-rs"
ARCHIVE = ROOT / f"{RELEASE}.xz"
BINARY_SHA = "b70ab5d49779ed24e7dbb9ea24acfd9f8ec584bf67620dde549d48711c8936b6"


def checksum(file):
    digest = hashlib.sha256()
    for block in iter(lambda: file.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def unpack(destination):
    """Periksa program sebelum menjalankannya dengan profil sementara."""
    digest = hashlib.sha256()
    with lzma.open(ARCHIVE, "rb") as source, destination.open("xb") as output:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            if output.tell() + len(block) > 64 * 1024 * 1024:
                raise ValueError("Ukuran program Send-rs tidak sesuai.")
            digest.update(block)
            output.write(block)
    if digest.hexdigest() != BINARY_SHA:
        raise ValueError("SHA-256 program Send-rs tidak cocok.")
    destination.chmod(0o700)
    profile = str(destination.parent)
    version = subprocess.run(
        [destination, "--version"],
        env={"HOME": profile, "XDG_CONFIG_HOME": profile, "XDG_DATA_HOME": profile},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        timeout=10,
        check=True,
    )
    if version.stdout.strip() != b"sendrs 0.12.0":
        raise ValueError("Versi program Send-rs tidak sesuai.")


def directory(home, relative):
    """Jangan ikuti tautan simbolik di pohon tujuan."""
    path = home
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f"Tujuan berupa tautan simbolik di {path}.")
        path.mkdir(mode=0o700, exist_ok=True)
    return path


def restore(home):
    home = home.expanduser().resolve()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = None
    targets = [
        (BASE / "profile/senders/config.toml", ROOT / "config.toml", 0o600),
        (BASE / "emoji.py", ROOT / "emoji.py", 0o700),
        (Path(".local/bin/wa"), ROOT / "wa", 0o700),
    ]
    compatible = platform.system() == "Linux" and platform.machine() in ("x86_64", "amd64")
    if compatible:
        targets.insert(0, (BASE / BINARY, None, 0o700))
    for relative, source, mode in targets:
        target = directory(home, relative.parent) / relative.name
        if source == ROOT / "config.toml" and (target.is_symlink() or target.exists()):
            continue
        if target.exists() and not target.is_file() and not target.is_symlink():
            raise ValueError(f"Tujuan bukan berkas biasa di {target}.")
        if target.is_file() and not target.is_symlink():
            expected = BINARY_SHA if source is None else hashlib.sha256(source.read_bytes()).hexdigest()
            with target.open("rb") as current:
                matches = checksum(current) == expected
            if matches and target.stat().st_mode & stat.S_IXUSR:
                continue
        else:
            matches = False
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / target.name
            if source is None:
                unpack(stage)
            else:
                shutil.copyfile(source, stage)
            stage.chmod(mode)
            if (target.exists() or target.is_symlink()) and not matches:
                if backup is None:
                    base = directory(home, Path(".local/state/backup"))
                    backup = Path(tempfile.mkdtemp(prefix="before-restore-wa-", dir=base))
                    print(f"Salinan berkas lama di {backup}", flush=True)
                previous = backup / relative
                previous.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                shutil.copy2(target, previous, follow_symlinks=False)
            os.replace(stage, target)
    if compatible:
        print("Pemulihan wa selesai. Gunakan wa --mock untuk mencoba tanpa akun.")
    else:
        print("Peluncur wa dan pemilih emoji siap. Program dalam cadangan hanya mendukung Linux x86-64.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(), help="Direktori pengguna tujuan")
    parser.add_argument("--install-deps", action="store_true", help="Opsi pemulihan bersama. Send-rs sudah disertakan untuk Linux x86-64.")
    args = parser.parse_args()
    try:
        restore(args.home)
    except (OSError, ValueError, EOFError, lzma.LZMAError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Gagal memulihkan wa. {error}\n")
