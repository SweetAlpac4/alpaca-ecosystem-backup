#!/usr/bin/python3
"""Render a local tab on Ghostty changes. Only explicit apply/rollback edits Ladybird."""
import base64
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

home = Path.home()
root = Path(__file__).resolve().parent
ghostty = home / '.config/ghostty/auto'
profile = Path('Ladybird/Profiles/default')
settings = home / '.config' / profile / 'Settings.json'
runtime = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')) / profile
backup = home / '.local/state/ladybird-rose/original.json'
changes = {
    'newTabPageURL': 'http://127.0.0.1:27461/',
    'appearance.colorTheme': 'lavender',
    'tabs.discardHiddenTabsAfterMinutes': 30,
}


def atomic(path, content):
    if path.is_file() and path.read_text() == content:
        return
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        try:
            f.write(content)
            f.flush()
            if path.exists():
                os.fchmod(f.fileno(), path.stat().st_mode & 0o777)
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def render():
    theme_file = ghostty / 'theme.ghostty'
    shader_file = ghostty / 'latar.ghostty'
    theme = 'mist' if theme_file.is_file() and 'Rose Pine Mist' in theme_file.read_text() else 'moon'
    shader = shader_file.read_text() if shader_file.is_file() else 'seigaiha.glsl'
    pattern = 'none'
    for name in ('kontur', 'seigaiha'):
        if name + '.glsl' in shader:
            pattern = f'url({name}-{theme}.png)'
            break
    html = (root / 'template.html').read_text()
    html = html.replace('@theme@', theme).replace('@pattern@', pattern)
    atomic(root / 'index.html', html)
    for asset in root.glob('*.png'):
        if asset.name in html:
            encoded = base64.b64encode(asset.read_bytes()).decode('ascii')
            html = html.replace(asset.name, 'data:image/png;base64,' + encoded)
    atomic(root / 'tab.html', html)


def edit(restore):
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (runtime / 'startup.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit('Tutup Ladybird sepenuhnya dulu.')
        for name in ('Ladybird.pid', 'Ladybird.pid.ui'):
            pid_file = runtime / name
            if pid_file.exists() and any((Path('/proc') / pid).is_dir()
                                         for pid in pid_file.read_text().split() if pid.isdigit()):
                sys.exit('Tutup Ladybird sepenuhnya dulu.')
        raw = settings.read_bytes()
        data = json.loads(raw)
        def field(path):
            section, _, key = path.rpartition('.')
            return (data[section] if section else data), key
        backup.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if restore:
            values = json.loads(backup.read_text())
        else:
            values = changes
            if not backup.exists():
                old = {}
                for path in changes:
                    target, key = field(path)
                    old[path] = target[key]
                atomic(backup, json.dumps(old, indent=2) + '\n')
        for path in changes:
            target, key = field(path)
            if not restore or target.get(key) == changes[path]:
                target[key] = values[path]
        if raw != settings.read_bytes():
            sys.exit('Pengaturan berubah selama proses. Coba lagi.')
        atomic(settings, json.dumps(data, ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    command = sys.argv[1:] or ['render']
    if command in (['apply'], ['render']):
        render()
        if command == ['apply']:
            edit(False)
    elif command == ['rollback']:
        edit(True)
    else:
        sys.exit('sync.py [apply|render|rollback]')
