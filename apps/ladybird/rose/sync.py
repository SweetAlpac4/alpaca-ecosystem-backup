#!/usr/bin/python3
"""Render the local new tab on Ghostty theme changes."""
import base64
import os
from pathlib import Path
import sys
import tempfile

home = Path.home()
root = Path(__file__).resolve().parent
ghostty = home / '.config/ghostty/auto'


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


if __name__ == '__main__':
    if sys.argv[1:] in ([], ['render']):
        render()
    else:
        sys.exit('sync.py [render]')
