#!/usr/bin/env bash
set -euo pipefail
cache=$HOME/.cache/codex-mayrell
cd "${1:-$cache/source}/codex-rs"
if [[ -x "$HOME/.cache/mayrell-build/rust/bin/rustc" ]]; then
  export PATH="$HOME/.cache/mayrell-build/rust/bin:$PATH"
fi
if [[ -d $cache/build-cargo ]]; then export CARGO_HOME="$cache/build-cargo"; fi
export PKG_CONFIG_PATH="$cache/deps/usr/lib/x86_64-linux-gnu/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_DEBUG_ASSERTIONS=false
export CARGO_PROFILE_DEV_OVERFLOW_CHECKS=false CARGO_PROFILE_DEV_STRIP=symbols
exec nice -n 10 cargo build --locked -j "${JOBS:-1}" -p codex-cli --bin codex
