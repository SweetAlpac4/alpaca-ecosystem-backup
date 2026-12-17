#!/bin/sh
# Rebuild against the local Qt 6 headers after a Qt upgrade.
set -eu
cd "$(dirname "$0")"
mkdir -p plugins/generic
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
"$(pkg-config --variable=libexecdir Qt6Core)/moc" $(pkg-config --cflags Qt6Widgets) controls.cpp -o "$build/controls.moc"
c++ -std=c++20 -Os -s -shared -fPIC -fvisibility=hidden -I"$build" controls.cpp $(pkg-config --cflags --libs Qt6Widgets) -o "$build/librosecontrols.so"
mv "$build/librosecontrols.so" plugins/generic/
