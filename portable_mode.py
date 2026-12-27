"""Explicit portable distribution. No implicit migration of an installed profile."""
import os
import sys
from pathlib import Path, PurePosixPath

MARKER = 'LibreGED.portable'
CONTENT = 'LibreGED NG portable v1\n'
PREFIX = 'portable:/'


def marked(base):
    marker = Path(base) / MARKER
    if not marker.exists() and not marker.is_symlink():
        return False
    if marker.is_symlink() or not marker.is_file() or marker.read_text(encoding='ascii') != CONTENT:
        raise ValueError('Marqueur portable invalide / Invalid portable marker')
    return True


def base_for_data(data):
    data = Path(data).resolve()
    for parent in data.parents:
        if marked(parent):
            return parent
    return None


def executable_base():
    if not getattr(sys, 'frozen', False):
        return None
    exe = Path(sys.executable)
    if sys.platform == 'darwin' and exe.parent.name == 'MacOS' and exe.parent.parent.name == 'Contents':
        app = exe.parent.parent.parent
        base = app.parent.resolve()
        if app.name.endswith('Portable.app') and not marked(base):
            raise ValueError('Portable: dossier marqueur introuvable. Extraire le ZIP complet / Extract the entire ZIP before launch.')
    elif sys.platform == 'linux' and os.environ.get('APPIMAGE'):
        base = Path(os.environ['APPIMAGE']).resolve().parent
    else:
        base = exe.resolve().parent
    return base if marked(base) else None


def encode(data, value):
    base = base_for_data(data)
    if base is None or not value:
        return value
    path = Path(value)
    if path.is_absolute():
        path = path.resolve()
        if path.is_relative_to(base):
            return PREFIX + path.relative_to(base).as_posix()
    return value


def decode(data, value):
    if not isinstance(value, str) or not value.startswith(PREFIX):
        return value
    base = base_for_data(data)
    if base is None:
        raise ValueError('Dossier portable introuvable / Portable folder not found')
    relative = PurePosixPath(value[len(PREFIX):])
    if relative.is_absolute() or not relative.parts or any(p in ('.','..') or ':' in p or '\\' in p for p in relative.parts):
        raise ValueError('Chemin portable invalide / Invalid portable path')
    target = base.joinpath(*relative.parts).resolve()
    if not target.is_relative_to(base):
        raise ValueError('Chemin portable hors support / Portable path outside folder')
    return str(target)


def default_root(data):
    base = base_for_data(data)
    return base / 'Documents' if base else Path.home() / 'LibreGED-Documents'


def backup_config(data, config, transform):
    """Only known path fields, never rewrite arbitrary user metadata."""
    result = dict(config)
    if 'directory' in result:
        result['directory'] = transform(data, result['directory'])
    if 'history' in result:
        result['history'] = [dict(row, path=transform(data, row['path'])) if isinstance(row, dict) and 'path' in row else row for row in result['history']]
    return result
