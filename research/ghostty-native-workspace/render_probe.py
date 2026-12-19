"""Launch a disposable Xvfb + Ghostty window and capture direct Kitty graphics."""
import os
import pathlib
import subprocess
import time

root = pathlib.Path(__file__).resolve().parent
home = root / "probe-home"
(home / ".config" / "ghostty").mkdir(parents=True, exist_ok=True)
logs = root / "render-probe.log"
screenshot = root / "ghostty-direct-gif.png"
screenshot_later = root / "ghostty-direct-gif-later.png"
xvfb = subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
ghostty = None
try:
    display = xvfb.stdout.readline().strip()
    if not display.isdigit():
        raise RuntimeError("Xvfb did not allocate a display")
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_CACHE_HOME=str(home / ".cache"), XDG_DATA_HOME=str(home / ".local/share"), DISPLAY=f":{display}", GDK_BACKEND="x11", TERM="xterm-ghostty", COLORTERM="truecolor")
    for key in ("TMUX", "TMUX_PANE", "PINFETCH_GHOSTTY"):
        env.pop(key, None)
    image = root.parent.parent / "terminal/pinfetch/config/images/ayame.gif"
    config = home / ".config/pinfetch/config"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(f"image = {image}\nimage_size = 34x10\nimage_position = left\ncontent = none\n")
    env["PYTHONPATH"] = str(root.parent.parent / "terminal/pinfetch/runtime")
    if os.environ.get("RAW_KITTEN") == "1":
        place = os.environ.get("KITTY_PLACE", "34x10@2x3")
        command = f'printf "\\033[2J\\033[HDirect Kitty graphics in Ghostty GTK, no tmux\\n"; kitten icat --passthrough=none --transfer-mode=file --place={place} "$IMAGE"; sleep 6'
        env["IMAGE"] = str(image)
    else:
        command = "python3 -c 'import os,sys; from pinfetch import config,image,panel; print(config.load(),image.kitten_cmd(),panel._plan(config.load(),[],120,40),file=sys.stderr); panel.preview(); import time; time.sleep(6)' 2>" + str(root / "pinfetch-preview.stderr")
    with logs.open("wb") as f:
        ghostty = subprocess.Popen(["ghostty", "--config-file=/dev/null", "--window-width=1000", "--window-height=650", "-e", "/bin/sh", "-c", command], env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(3)
    capture_env = dict(env, DISPLAY=f":{display}")
    subprocess.run(["import", "-display", f":{display}", "-window", "root", str(screenshot)], env=capture_env, timeout=10, check=True)
    time.sleep(1.2)
    subprocess.run(["import", "-display", f":{display}", "-window", "root", str(screenshot_later)], env=capture_env, timeout=10, check=True)
    compare = subprocess.run(["compare", "-metric", "AE", str(screenshot), str(screenshot_later), "null:"], text=True, capture_output=True)
    print(f"display=:{display} ghostty_pid={ghostty.pid} screenshot={screenshot} later={screenshot_later} changed_pixels={compare.stderr.strip()}")
finally:
    if ghostty and ghostty.poll() is None:
        ghostty.terminate()
        try:
            ghostty.wait(timeout=3)
        except subprocess.TimeoutExpired:
            ghostty.kill(); ghostty.wait()
    if xvfb.poll() is None:
        xvfb.terminate()
        try:
            xvfb.wait(timeout=3)
        except subprocess.TimeoutExpired:
            xvfb.kill(); xvfb.wait()
