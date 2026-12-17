#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec "${RUSTC:-rustc}" --edition=2021 -C opt-level=s -C lto -C strip=symbols -C panic=abort main.rs -o ramtop
