#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
src=${1:-$HOME/.cache/codex-mayrell/source}
binary="$src/codex-rs/target/debug/codex"
stock=$(readlink -f "$HOME/.codex/packages/standalone/current")
version=$("$stock/bin/codex" --version | cut -d' ' -f2)
[[ $("$binary" --version) == "codex-cli $version" ]] || { echo 'Version mismatch' >&2; exit 1; }
pkg="$root/releases/$version-$(sha256sum "$binary" | cut -c1-12)"
mkdir -p "$pkg/bin"
if [[ ! -e "$pkg/bin/codex" ]]; then
  cp -a "$stock"/{codex-resources,codex-path,codex-package.json} "$pkg/"
  cp -a "$stock/bin"/{codex-exec-server,codex-code-mode-host} "$pkg/bin/"
  install -m 755 "$binary" "$pkg/bin/codex"
  printf '%s\n' "$stock/bin/codex" >"$pkg/upstream"
fi
echo "$pkg"
