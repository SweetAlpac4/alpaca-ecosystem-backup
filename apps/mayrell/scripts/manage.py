"""Install only TUI preferences. Keep all profile data in place."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
home = Path.home()
command = home / ".local/bin/codex"
official = home / ".codex/packages/standalone/current/bin/codex"
state = root / "backup" / "active.json"
visual = (root / "assets/tui.toml").read_text()
values = tomllib.loads(visual)["tui"]
assets = {
    "pets/mayrell": root / "assets/mayrell",
    "themes/mayrell.tmTheme": root / "assets/mayrell.tmTheme",
}
profiles = [home / name for name in (".codex", ".codex-alpaca", ".codex-business", ".codex-plus")]


def check(ok, message):
    if not ok:
        raise SystemExit(message)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


def link(target, path):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        new = Path(tmp) / "link"
        new.symlink_to(target)
        os.replace(new, path)


def update(text, changes):
    before = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    start = next(
        (i + 1 for i, line in enumerate(lines) if re.fullmatch(r"\s*\[tui\]\s*(?:#.*)?", line.rstrip())),
        None,
    )
    if start is None:
        check("tui" not in before, "Expected [tui] as a TOML table")
        lines = (text.rstrip("\n") + "\n\n[tui]\n" if text else "[tui]\n").splitlines(keepends=True)
        before["tui"] = {}
        start = len(lines)
    for key, item in changes.items():
        original = before["tui"].get(key)
        end = next(
            (i for i in range(start, len(lines)) if lines[i].lstrip().startswith("[")), len(lines)
        )
        index = next(
            (i for i in range(start, end) if re.match(r"^\s*" + key + r"\s*=", lines[i])), None
        )
        check(original is None or index is not None, "Unsupported TOML spelling for " + key)
        if item is None:
            if index is not None:
                lines.pop(index)
            before["tui"].pop(key, None)
        else:
            replacement = f"{key} = {json.dumps(item, ensure_ascii=False)}\n"
            if index is None:
                lines.insert(start, replacement)
            else:
                lines[index] = replacement
            before["tui"][key] = item
    result = "".join(lines)
    check(tomllib.loads(result) == before, "Unexpected configuration difference")
    return result


def save(data):
    write(state, json.dumps(data, indent=2))


def rollback():
    if not state.exists():
        print("No managed installation")
        return
    data = json.loads(state.read_text())
    if command.is_symlink() and command.readlink() == root / "launch":
        link(data["original"], command)
    for entry in data["profiles"]:
        path = Path(entry["path"])
        cfg = path / "config.toml"
        if cfg.is_file() and not cfg.is_symlink():
            now = cfg.read_text()
            orig = Path(entry["snapshot"]).read_text() if entry["snapshot"] else ""
            if now == update(orig, values):
                if entry["snapshot"]:
                    write(cfg, orig)
                else:
                    cfg.unlink()
            else:
                active = tomllib.loads(now).get("tui", {})
                old = tomllib.loads(orig).get("tui", {})
                changes = {k: old.get(k) for k, v in values.items() if active.get(k) == v}
                if changes:
                    write(cfg, update(now, changes))
        for dest, src in assets.items():
            file = path / dest
            if file.is_symlink() and file.readlink() == src:
                file.unlink()
    state.rename(state.with_name(data["id"] + ".json"))
    print("Restored stock Codex and previous visual settings")


def install():
    check(not state.exists(), "Already installed. Run rollback before reinstalling.")
    check(
        command.is_symlink() and command.resolve() == official.resolve(),
        "Unexpected Codex launcher",
    )
    check(
        (root / "active/upstream").read_text().strip() == str(official.resolve(strict=True)),
        "Version mismatch",
    )
    binary = root / "active/bin/codex"
    with binary.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    check(
        (root / "active/tested.sha256").read_text().strip() == digest,
        "Binary has not passed smoke tests",
    )
    state.parent.mkdir(exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="tui-", dir=state.parent))
    data = dict(id=backup.name, original=str(command.readlink()), profiles=[])
    prepared = []
    for path in profiles:
        cfg = path / "config.toml"
        if path != home / ".codex" and not path.is_dir():
            continue
        check(not cfg.is_symlink(), f"Unexpected symlink: {cfg}")
        original = cfg.read_text() if cfg.exists() else None
        final = update(original or "", values)
        for dest in assets:
            check(not os.path.lexists(path / dest), f"Existing asset: {path / dest}")
        snapshot = None
        if original is not None:
            snapshot = backup / (path.name + ".toml")
            write(snapshot, original)
        data["profiles"].append(dict(path=str(path), snapshot=str(snapshot) if snapshot else None))
        prepared.append((path, original, final))
    save(data)
    try:
        for path, original, final in prepared:
            for dest, src in assets.items():
                file = path / dest
                file.parent.mkdir(parents=True, exist_ok=True)
                file.symlink_to(src)
            cfg = path / "config.toml"
            current = cfg.read_text() if cfg.exists() else None
            check(current == original, "Concurrent edit to " + str(cfg))
            write(cfg, final)
        link(root / "launch", command)
    except BaseException:
        rollback()
        raise
    print("Installed for", ", ".join(path.name for path, _, _ in prepared))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "rollback"])
    args = parser.parse_args()
    (rollback if args.action == "rollback" else install)()
