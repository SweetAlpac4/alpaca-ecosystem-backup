"""Exercise the isolated Ghostty keybind layout and capture its native splits."""
import os
import pathlib
import shutil
import subprocess
import time

root = pathlib.Path(__file__).resolve().parent
home = root / "prototype-home"
(home / ".config/ghostty").mkdir(parents=True, exist_ok=True)
(home / ".config/ghostty/config").write_text((root / "native-prototype.ghostty").read_text())
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local/share"),
           XDG_CACHE_HOME=str(home / ".cache"), GDK_BACKEND="x11", TERM="xterm-ghostty")
for key in ("TMUX", "TMUX_PANE", "PINFETCH_GHOSTTY"):
    env.pop(key, None)
xvfb = subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, start_new_session=True)
ghostty = None
try:
    display = xvfb.stdout.readline().strip()
    env["DISPLAY"] = f":{display}"
    xdotool = os.environ.get("XDO_PATH") or shutil.which("xdotool")
    if not xdotool:
        raise RuntimeError("xdotool is required to send key sequences to the private Xvfb surface")
    xenv = dict(env)
    if os.environ.get("XDO_LIBDIR"):
        xenv["LD_LIBRARY_PATH"] = os.environ["XDO_LIBDIR"]

    def sequence(letter):
        subprocess.run([xdotool, "key", "--clearmodifiers", "ctrl+b"], env=xenv, check=True, timeout=3)
        time.sleep(.15)
        subprocess.run([xdotool, "key", "--clearmodifiers", letter], env=xenv, check=True, timeout=3)
    with (root / "native-prototype.log").open("wb") as log:
        ghostty = subprocess.Popen(["ghostty", "--window-width=1000", "--window-height=650"], env=env,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(2)
    sequence("b"); time.sleep(.25); sequence("n"); time.sleep(.35)
    sequence("b"); time.sleep(.25); sequence("s"); time.sleep(.35)
    shot = root / "native-workspace.png"
    subprocess.run(["import", "-display", f":{display}", "-window", "root", str(shot)], env=env, check=True, timeout=10)
    print(f"display=:{display} ghostty_pid={ghostty.pid} screenshot={shot}")
finally:
    if ghostty and ghostty.poll() is None:
        ghostty.terminate()
        try: ghostty.wait(timeout=3)
        except subprocess.TimeoutExpired: ghostty.kill(); ghostty.wait()
    if xvfb.poll() is None:
        xvfb.terminate()
        try: xvfb.wait(timeout=3)
        except subprocess.TimeoutExpired: xvfb.kill(); xvfb.wait()
