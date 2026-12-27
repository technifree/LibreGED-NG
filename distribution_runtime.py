"""Shared launch helpers for source and frozen distributions."""
import os
import sys
import subprocess
from pathlib import Path


def frozen():
    return bool(getattr(sys, 'frozen', False))


def companion_command(base):
    if frozen():
        return [console_executable(), '--companion', '--stdin-ticket']
    return [sys.executable, str(Path(base) / 'companion' / 'companion.py'), '--stdin-ticket']


def external_environment():
    """Restore the system library search path for native external applications."""
    env = os.environ.copy()
    if frozen() and sys.platform.startswith('linux'):
        original = env.get('LD_LIBRARY_PATH_ORIG')
        if original is None:
            env.pop('LD_LIBRARY_PATH', None)
        else:
            env['LD_LIBRARY_PATH'] = original
    return env


def console_executable():
    if frozen() and sys.platform == 'win32':
        return str(Path(sys.executable).with_name('LibreGED-NG.exe'))
    return sys.executable


def hidden_process_options():
    # Windows only: console engine and helper tools can still use redirected
    # standard streams without displaying a black console window.
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}


def office_executable():
    import shutil
    candidate = shutil.which('libreoffice') or shutil.which('soffice')
    if candidate:
        return candidate
    if sys.platform == 'darwin':
        for folder in (Path('/Applications'), Path.home()/'Applications'):
            path = folder/'LibreOffice.app/Contents/MacOS/soffice'
            if path.is_file(): return str(path)
        return None
    if sys.platform != 'win32': return None
    for folder in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        if not os.environ.get(folder):
            continue
        for name in ('soffice.com', 'soffice.exe'):
            path = Path(os.environ[folder]) / 'LibreOffice' / 'program' / name
            if path.is_file():
                return str(path)
    return None
