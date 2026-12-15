#!/usr/bin/env bash
# Pass a clean checkout of the matching official Codex tag.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "${1:?Usage: prepare.sh /path/to/codex [patch-version]}"
version=$(python3 -c 'import tomllib; print(tomllib.load(open("codex-rs/Cargo.toml","rb"))["workspace"]["package"]["version"])')
patch="$root/patches/${2:-0.177.4}.patch"
echo "Checking $patch against Codex $version"
git apply --check "$patch"
git apply "$patch"
cmp codex-rs/tui/src/mayrell_mascot.rs "$root/assets/mascot.rs"
cd codex-rs
python3 - <<'PY'
import pathlib, tomllib
manifest = tomllib.loads(pathlib.Path("Cargo.toml").read_text())
version = manifest["workspace"]["package"]["version"]
lock = pathlib.Path("Cargo.lock")
before = lock.read_text()
for block in before.split("[[package]]")[1:]:
    item = tomllib.loads(block)
    if "source" not in item and item.get("version") == "0.0.0":
        before = before.replace("[[package]]"+block, "[[package]]"+block.replace('version = "0.0.0"', f'version = "{version}"',1),1)
lock.write_text(before)
PY
echo "Applied TUI patch to $version. Build and test before switching."
