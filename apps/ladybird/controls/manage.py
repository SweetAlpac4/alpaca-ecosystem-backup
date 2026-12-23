#!/usr/bin/python3
"""Build, verify and run the Ladybird customization against the APT browser."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BROWSER = Path("/usr/bin/ladybird")
DESKTOP = "org.ladybird.Ladybird.desktop"
SOURCE = ("controls.cpp", "sleep.h", "pressure.h", "controls.json", "build.sh")
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ladybird-rose"
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ladybird-rose"
HOME = Path.home()
READY = b"rosecontrols: compatible browser window"


def stamp(path):
    info = Path(path).stat()
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def write_json(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as file:
        json.dump(data, file)
    Path(file.name).replace(path)


def clean_env():
    env = os.environ.copy()
    for key in ("QT_PLUGIN_PATH", "QT_QPA_GENERIC_PLUGINS", "QT_QPA_PLATFORMTHEME",
                "QT_STYLE_OVERRIDE", "QT_LOGGING_RULES", "QT_MESSAGE_PATTERN"):
        env.pop(key, None)
    env["QT_QPA_PLATFORM"] = "offscreen"
    return env


def runtime():
    resolved = BROWSER.resolve(strict=True)
    output = subprocess.check_output(["ldd", resolved], text=True, timeout=5)
    if "not found" in output:
        raise RuntimeError("Ladybird has unresolved runtime libraries")
    qt = dict(re.findall(r"^\s*(libQt\S+) => (/\S+)", output, re.M))
    if not {"libQt6Core.so.6", "libQt6Gui.so.6", "libQt6Widgets.so.6"} <= qt.keys():
        raise RuntimeError("Ladybird does not resolve Qt 6 Core, GUI and Widgets")
    core = ctypes.CDLL(qt["libQt6Core.so.6"])
    qversion = getattr(core, "qVersion", None)
    if qversion is None:
        raise RuntimeError("QtCore does not export qVersion")
    qversion.restype = ctypes.c_char_p
    version = qversion().decode("ascii")
    browser = subprocess.check_output([BROWSER, "--version"], env=clean_env(),
                                      stderr=subprocess.DEVNULL, text=True, timeout=8).strip()
    if not browser.startswith("Version "):
        raise RuntimeError("Ladybird did not report its version")
    return browser.removeprefix("Version "), version, qt


def watched_paths(qt):
    hub = BROWSER.resolve().parent.parent / "libexec/ladybird-hub"
    files = [str(BROWSER), *sorted(qt.values())]
    if hub.is_file():
        files.append(str(hub))
    if Path("/etc/ld.so.cache").is_file():
        files.append("/etc/ld.so.cache")
    return files


def load_json(path):
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def plugin_env(directory, env):
    env = env.copy()
    for key, value, separator in (("QT_PLUGIN_PATH", str(directory), ":"),
                                  ("QT_QPA_GENERIC_PLUGINS", "rosecontrols", ",")):
        env[key] = value + (separator + env[key] if env.get(key) else "")
    return env


def probe(directory):
    env = plugin_env(directory, clean_env())
    env["ROSE_LADYBIRD_PROBE"] = "1"
    with tempfile.TemporaryDirectory(prefix="rose-probe-") as temp:
        root = Path(temp)
        env["XDG_RUNTIME_DIR"] = str(root)
        env["XDG_CONFIG_HOME"] = str(root / "config")
        env["XDG_CACHE_HOME"] = str(root / "cache")
        env["XDG_DATA_HOME"] = str(root / "data")
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
        with (root / "probe.log").open("w+b") as log:
            with subprocess.Popen([BROWSER, "--profile-path", root / "profile",
                                   "--force-cpu-painting", "about:blank"],
                                  env=env, stdout=log, stderr=log, start_new_session=True) as browser:
                try:
                    browser.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                finally:
                    try:
                        os.killpg(browser.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        browser.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        os.killpg(browser.pid, signal.SIGKILL)
                log.seek(0)
                report = log.read()
                if READY not in report:
                    raise RuntimeError("Qt widget and native Unload Tab probe failed: "
                                       + report[-1500:].decode(errors="replace").strip())


def compatible(retry=False):
    if any(os.environ.get(name) for name in ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT")):
        raise RuntimeError("dynamic loader overrides are present")
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (CACHE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        build_source = b"".join((HERE / name).read_bytes() for name in SOURCE)
        source = hashlib.sha256(build_source + Path(__file__).read_bytes()).hexdigest()
        record = load_json(CACHE / "runtime.json")
        try:
            unchanged = record.get("source") == source and all(
                stamp(path) == saved for path, saved in record["watch"].items())
            unchanged = unchanged and isinstance(record.get("build"), str)
        except (OSError, KeyError, AttributeError, TypeError):
            unchanged = False
        if unchanged and record.get("error") and not retry:
            raise RuntimeError(record["error"])
        if unchanged and not record.get("error"):
            plugin = CACHE / record["build"] / "generic/librosecontrols.so"
            if plugin.is_file() and stamp(plugin) == record.get("plugin"):
                return plugin.parent.parent, record

        browser, qt_version, qt = runtime()
        watch = {path: stamp(path) for path in watched_paths(qt)}
        key = hashlib.sha256(json.dumps([hashlib.sha256(build_source).hexdigest(), qt_version, qt], sort_keys=True).encode()).hexdigest()[:24]
        directory = CACHE / key
        plugin = directory / "generic/librosecontrols.so"
        previous = record
        record = dict(source=source, watch=watch, browser=browser, qt=qt_version,
                      libraries=qt, build=key)
        try:
            if (not plugin.is_file() or (previous.get("build") == key
                    and previous.get("plugin") and stamp(plugin) != previous["plugin"])):
                plugin.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=CACHE) as temp:
                    built = Path(temp) / plugin.name
                    result = subprocess.run(["sh", HERE / "build.sh", built], capture_output=True,
                                            text=True, timeout=120)
                    if result.returncode:
                        raise RuntimeError("Qt plugin build failed: " + result.stderr.strip()[-1500:])
                    built.replace(plugin)
            probe(directory)
            if watch != {path: stamp(path) for path in watch}:
                raise RuntimeError("Ladybird or Qt changed during validation")
            record["plugin"] = stamp(plugin)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            record["error"] = str(exc)
            write_json(CACHE / "runtime.json", record)
            raise
        write_json(CACHE / "runtime.json", record)
        return directory, record


def launch(arguments):
    if not any(flag in arguments for flag in ("--version", "--help")):
        try:
            directory, _ = compatible()
            env = plugin_env(directory, os.environ)
            extension = HERE / "chatgpt"
            if env.get("LADYBIRD_CHATGPT", "1") != "0" and (extension / "manifest.json").is_file():
                arguments = ["--load-extension", str(extension), *arguments]
            os.execve(BROWSER, [str(BROWSER), *arguments], env)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            print(f"Ladybird Rosé: starting the APT browser directly ({exc})", file=sys.stderr)
    os.execv(BROWSER, [str(BROWSER), *arguments])


def replace_link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        link = Path(temp) / path.name
        link.symlink_to(target)
        link.replace(path)


def launchers(action):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    saved = STATE / "apt-launchers"
    active = HOME / ".local/bin/ladybird"
    menu = HOME / ".local/share/applications" / DESKTOP
    targets = {active: HERE / "run", menu: saved / DESKTOP}
    with (STATE / "launchers.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == "apply":
            compatible(retry=True)
            saved.mkdir(mode=0o700, exist_ok=True)
            manifest = saved / "original.json"
            if not manifest.exists():
                originals = {}
                for path, target in targets.items():
                    # Replace legacy Rose links, but roll back to the official APT browser.
                    if path.is_symlink() and path.resolve() == target:
                        originals[str(path)] = None
                    elif path.is_symlink():
                        originals[str(path)] = {"link": str(path.readlink())}
                    elif path.is_file():
                        shutil.copy2(path, saved / (path.name + ".previous"))
                        originals[str(path)] = {"file": path.name + ".previous"}
                    elif path.exists():
                        raise RuntimeError(f"Unexpected launcher type: {path}")
                    else:
                        originals[str(path)] = None
                write_json(manifest, originals)
            desktop = Path("/usr/share/applications") / DESKTOP
            executable = '"' + str(active).replace("\\", "\\\\").replace('"', '\\"') + '"'
            text, count = re.subn(r"(?m)^Exec=(?:/opt/ladybird/bin/|/usr/bin/)?ladybird(?=\s|$)",
                                  lambda _: "Exec=" + executable, desktop.read_text())
            if not count:
                raise RuntimeError("APT desktop entry has an unfamiliar Exec command")
            with tempfile.TemporaryDirectory(dir=saved) as temp:
                entry = Path(temp) / DESKTOP
                entry.write_text(text)
                if shutil.which("desktop-file-validate"):
                    subprocess.run(["desktop-file-validate", entry], check=True)
                entry.replace(saved / DESKTOP)
            for path, target in targets.items():
                if not path.is_symlink() or path.readlink() != target:
                    replace_link(path, target)
        else:
            manifest = saved / "original.json"
            originals = load_json(manifest)
            for path, target in targets.items():
                if not path.is_symlink() or path.readlink() != target:
                    continue
                prior = originals.get(str(path))
                if prior and "link" in prior:
                    replace_link(path, prior["link"])
                elif prior and "file" in prior:
                    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                        copy = Path(temp) / path.name
                        shutil.copy2(saved / prior["file"], copy)
                        copy.replace(path)
                else:
                    path.unlink()
            if manifest.is_file():
                manifest.unlink()
            if action == "uninstall":
                shutil.rmtree(saved, ignore_errors=True)
                shutil.rmtree(CACHE, ignore_errors=True)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if action == "launch":
        launch(sys.argv[2:])
    elif action in ("check", "status"):
        _, record = compatible(retry=action == "check")
        print(f'Ladybird {record["browser"]}, Qt {record["qt"]} · customization compatible')
        if action == "status":
            launcher = HOME / ".local/bin/ladybird"
            active = launcher.is_symlink() and launcher.resolve() == HERE / "run"
            print("User launcher " + ("active" if active else "inactive"))
        if action == "check":
            for library, path in sorted(record["libraries"].items()):
                print(f"{library} -> {Path(path).resolve()}")
    elif action in ("apply", "rollback", "uninstall"):
        launchers(action)
        if action == "uninstall":
            # Remove only the installed module files. The legacy plugin,
            # theme assets and systemd units have separate ownership.
            installed = HOME / ".local/share/ladybird-rose/controls"
            if HERE == installed:
                for name in (*SOURCE, "run", "manage.py", "chatgpt/manifest.json",
                             "chatgpt/conversation.js", "chatgpt/conversation.css"):
                    (HERE / name).unlink(missing_ok=True)
                (HOME / ".local/bin/ladybird-controls").unlink(missing_ok=True)
    else:
        raise RuntimeError("ladybird-controls [check|status|apply|rollback|uninstall]")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Ladybird Rosé: {exc}")
