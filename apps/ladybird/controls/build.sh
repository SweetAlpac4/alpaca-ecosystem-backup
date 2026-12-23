#!/bin/sh
# Build just the Qt generic plugin. Optionally use an extracted distro SDK.
set -eu
cd "$(dirname "$0")"
output=${1:-"$PWD/plugins/generic/librosecontrols.so"}
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
if [ -n "${ROSE_QT_SDK:-}" ]; then
    include="$ROSE_QT_SDK/usr/include/$(c++ -print-multiarch)/qt6"
    moc="$ROSE_QT_SDK/usr/lib/qt6/libexec/moc"
    set -- -I"$include" -I"$include/QtCore" -I"$include/QtGui" -I"$include/QtWidgets"
    libs='-l:libQt6Widgets.so.6 -l:libQt6Gui.so.6 -l:libQt6Core.so.6'
else
    moc="$(pkg-config --variable=libexecdir Qt6Core)/moc"
    set -- $(pkg-config --cflags Qt6Widgets)
    libs=$(pkg-config --libs Qt6Widgets)
fi
"$moc" "$@" controls.cpp -o "$build/controls.moc"
c++ -std=c++20 -Os -s -shared -fPIC -fvisibility=hidden -Wl,-z,defs -I"$build" "$@" controls.cpp $libs -o "$output"
