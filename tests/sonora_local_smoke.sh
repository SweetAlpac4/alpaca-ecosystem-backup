#!/bin/bash
# Optional Linux integration test with a private bus, audio server and null sink.
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in dbus-run-session pipewire pipewire-pulse wireplumber pw-cli pw-dump pw-record pw-top tmux gdbus; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
work=$(mktemp -d /tmp/sonora-smoke.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
./restore.py --home "$work" --only sonora >/dev/null
export HOME=$work XDG_RUNTIME_DIR=$work/run GIO_USE_VFS=local
export SONORA_MEMORY_SCRIPT="$PWD/tests/sonora_local_memory.py"
unset DISPLAY WAYLAND_DISPLAY TMUX TMUX_PANE XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME \
      PULSE_SERVER PIPEWIRE_REMOTE PIPEWIRE_RUNTIME_DIR PULSE_RUNTIME_PATH
mkdir -m700 -p "$work/run" "$work/.config/wireplumber/wireplumber.conf.d" "$work/music"
cat >"$work/.config/wireplumber/wireplumber.conf.d/10-fixture.conf" <<'EOF'
wireplumber.profiles = {
  main = {
    monitor.alsa = disabled
    monitor.alsa-midi = disabled
    monitor.bluez = disabled
    monitor.bluez-midi = disabled
    monitor.v4l2 = disabled
    monitor.libcamera = disabled
  }
}
EOF
python3 - <<'PY'
from array import array
from math import sin, tau
from pathlib import Path
import wave

root = Path.home() / "music"
for name, hz in (("alpha", 440), ("beta", 880)):
    with wave.open(str(root / (name + ".wav")), "wb") as output:
        output.setparams((2, 2, 48000, 0, "NONE", ""))
        second = array("h", (int(8192 * sin(hz * tau * i / 48000))
                            for i in range(48000) for channel in range(2)))
        for _ in range(30):
            output.writeframes(second)
(root / "alpha.lrc").write_text("[00:00.00]Fixture lyrics")
(root / "list.m3u").write_text("beta.wav\nalpha.wav\n")
short = Path.home() / "short"
short.mkdir()
for name in ("one", "two"):
    with wave.open(str(short / (name + ".wav")), "wb") as output:
        output.setparams((2, 2, 48000, 0, "NONE", ""))
        output.writeframes(second)
PY
dbus-run-session -- bash -eu <<'SESSION'
cd "$HOME"
export PULSE_SINK=alpaca_fixture
panel=$HOME/.local/bin/spotify-panel
mux() { tmux -S "$HOME/run/test" -f /dev/null "$@"; }
cleanup() {
    mux kill-server 2>/dev/null || true
    kill "$pw" "${pulse:-}" "${manager:-}" 2>/dev/null || true
    wait || true
}
pipewire >pw.log 2>&1 & pw=$!
trap cleanup EXIT
sleep .5
wireplumber >wp.log 2>&1 & manager=$!
pipewire-pulse >pulse.log 2>&1 & pulse=$!
sleep 1
pw-cli create-node adapter '{ factory.name=support.null-audio-sink node.name=alpaca_fixture media.class=Audio/Sink object.linger=true audio.position=[ FL FR ] }'
sleep 1
if [[ -n ${SONORA_MEMORY_SECONDS:-} ]]; then
    /usr/bin/python3 "$SONORA_MEMORY_SCRIPT" "$HOME/music" "$SONORA_MEMORY_SECONDS"
    exit
fi
wait_for() {
    for i in {1..100}; do
        if mux capture-pane -p -t :0 | grep -Fq "$1"; then return; fi
        sleep .05
    done
    mux capture-pane -p -t :0
    echo "Timed out waiting for $1" >&2
    exit 1
}
wait_mode() {
    for i in {1..40}; do
        if "$panel" --remote status | python3 -c '
import json, sys
s = json.load(sys.stdin)
raise SystemExit((str(s["Shuffle"]), s["LoopStatus"]) != tuple(sys.argv[1:]))' "$1" "$2"; then
            return
        fi
        sleep .05
    done
    echo "Timed out waiting for Shuffle=$1 LoopStatus=$2" >&2
    exit 1
}
streams() {
    pw-dump -N | python3 -c '
import json, sys
print(sum((n.get("info") or {}).get("props", {}).get("media.class") == "Stream/Output/Audio"
          for n in json.load(sys.stdin)))'
}
if "$panel" --remote status; then
    echo "Unexpected remote success without a session" >&2
    exit 1
fi
test ! -e "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
mux new-session -d -x 47 -y 28 "$panel" --local "$HOME/music" --keep-playing
wait_for alpha
mux send-keys Space
wait_for 'Fixture lyrics'
"$panel" --remote status | python3 -c 'import json, sys; assert json.load(sys.stdin)["PlaybackStatus"] == "Playing"'
"$panel" --remote diagnostics | python3 -c '
import json, sys
info = json.load(sys.stdin)
assert info["sample_rate_hz"] == 48000 and info["format"] == "S16LE", info
assert info["channels"] == 2 and "alpaca_fixture" in info["sinks"], info
assert info["xruns_and_errors"] >= 0 and info["buffer_period_ms"] > 0, info'
"$panel" --sleep 30 | grep -q '"sleep_seconds": 30'
"$panel" --sleep 0 | grep -q '"sleep_seconds": 0'
"$panel" --remote pause
wait_for Dijeda
wait_for '1 Ulang satu'
mux send-keys S 1
wait_mode True Track
gdbus call --session --dest org.mpris.MediaPlayer2.AlpacaSonora \
    --object-path /org/mpris/MediaPlayer2 --method org.freedesktop.DBus.Properties.Get \
    org.mpris.MediaPlayer2.Player LoopStatus | grep -q Track
gdbus call --session --dest org.mpris.MediaPlayer2.AlpacaSonora \
    --object-path /org/mpris/MediaPlayer2 --method org.freedesktop.DBus.Properties.Set \
    org.mpris.MediaPlayer2.Player Shuffle '<false>' >/dev/null
wait_mode False Track
gdbus call --session --dest org.mpris.MediaPlayer2.AlpacaSonora \
    --object-path /org/mpris/MediaPlayer2 --method org.freedesktop.DBus.Properties.Set \
    org.mpris.MediaPlayer2.Player LoopStatus "<'Playlist'>" >/dev/null
wait_mode False Playlist
"$panel" --remote shuffle-on
wait_mode True Playlist
mux send-keys 0
wait_mode False None
"$panel" --remote status | python3 -c 'import json, sys; assert json.load(sys.stdin)["PlaybackStatus"] == "Paused"'
"$panel" --remote play
wait_for Memutar
"$panel" --sleep 1 | grep -q '"sleep_seconds": 1'
wait_for Dijeda
"$panel" --remote play
wait_for Memutar
mux send-keys v
wait_for '▁▁'
mux new-window -d "$panel"
sleep 1
test "$(streams)" = 1
gdbus call --session --dest org.mpris.MediaPlayer2.AlpacaSonora \
    --object-path /org/mpris/MediaPlayer2 --method org.freedesktop.DBus.Properties.Get \
    org.mpris.MediaPlayer2 DesktopEntry | grep -q alpacasonora
gdbus call --session --dest org.mpris.MediaPlayer2.AlpacaSonora \
    --object-path /org/mpris/MediaPlayer2 --method org.mpris.MediaPlayer2.Player.Next >/dev/null
wait_for beta
mux send-keys Left
wait_for alpha
mux send-keys p
wait_for '› list'
wait_for 'S Putar acak'
mux send-keys S
wait_mode True None
mux send-keys p
wait_for '› list'
mux send-keys 0
wait_mode False None
wait_for beta
mux send-keys p
wait_for '› list'
mux send-keys Enter
wait_for beta
mux send-keys /
wait_for 'Judul atau artis'
mux send-keys a l p h a Enter
wait_for 'Hasil pencarian'
wait_for '› alpha'
mux send-keys Down Enter
wait_for 'Memutar'
mux kill-server
sleep 2
test "$(streams)" = 1
mux new-session -d -x 47 -y 28 "$panel"
wait_for alpha
mux send-keys Space
wait_for Dijeda
mux send-keys q
sleep 2
test "$(streams)" = 0
test ! -S "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
"$panel" --local "$HOME/music" --headless
"$panel" --remote status | python3 -c 'import json, sys; assert json.load(sys.stdin)["PlaybackStatus"] == "Playing"'
if mux list-sessions 2>/dev/null; then
    echo "Headless command unexpectedly opened tmux" >&2
    exit 1
fi
"$panel" --remote pause
sleep 2
test "$(streams)" = 0
test ! -S "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
test ! -e "$HOME/.local/share/alpaca-sonora/listening.sqlite3"
# Real GStreamer EOS should restart the same track, allow an explicit skip,
# then wrap the whole queue and finally stop when both options are reset.
"$panel" --local "$HOME/short" --headless
"$panel" --remote repeat-one
sleep 1.25
"$panel" --remote status | python3 -c '
import json, sys
s = json.load(sys.stdin)
assert s["PlaybackStatus"] == "Playing" and s["Metadata"]["xesam:title"] == "one", s
assert int(s["Metadata"]["mpris:trackid"].split("/")[-1]) > 1, s'
"$panel" --remote next
"$panel" --remote repeat-all
sleep 1.25
"$panel" --remote status | python3 -c '
import json, sys
s = json.load(sys.stdin)
assert s["PlaybackStatus"] == "Playing" and s["Metadata"]["xesam:title"] == "one", s'
"$panel" --remote sequential
sleep 3.5
test "$(streams)" = 0
test ! -S "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
install -d -m 700 "$HOME/.config/alpaca-sonora"
printf '%s\n' on > "$HOME/.config/alpaca-sonora/resume-local"
printf '%s\n' on > "$HOME/.config/alpaca-sonora/listening-stats"
"$panel" --local "$HOME/music" --headless
"$panel" --remote next
sleep 2
"$panel" --remote pause
sleep 2
test ! -S "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
"$panel" --listening-stats | python3 -c '
import json, sys
result, = json.load(sys.stdin)
assert result["source"] == "local" and result["seconds"] >= 1 and result["starts"] >= 1, result'
"$panel" --local "$HOME/music" --headless
sleep 1
"$panel" --remote status | python3 -c '
import json, sys
status = json.load(sys.stdin)
assert status["PlaybackStatus"] == "Playing", status
assert status["Metadata"]["xesam:title"] == "beta" and status["Position"] >= 2_000_000, status'
"$panel" --remote pause
sleep 2
test "$(streams)" = 0
test ! -S "$XDG_RUNTIME_DIR/pinfetch-$(id -u)/sonora.sock"
echo "Sonora local playback, modes, MPRIS, queue and cleanup passed."
SESSION
