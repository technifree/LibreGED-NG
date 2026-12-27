"""Exercise real cross-process Windows activation, without starting a GUI."""
import argparse
import queue
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary', type=Path)
    args = p.parse_args()
    if sys.platform != 'win32':
        p.error('Windows-only test')
    from desktop_ipc_windows import WindowsDesktopChannel
    from runtime_profile import ProfileLock
    command = [str(args.binary.resolve())] if args.binary else [sys.executable, str(ROOT/'libreged_launcher.py')]
    with tempfile.TemporaryDirectory(prefix='lg-win-ipc-') as name:
        profile = Path(name)/'profile'
        events = queue.Queue()
        primary = WindowsDesktopChannel(profile, events)
        try:
            assert primary.claim()
            with ProfileLock(profile):
                for show in (False, True, False):
                    subprocess.run([*command,'--desktop','--data',str(profile), *(['--no-tray'] if show else [])],
                                   check=True, timeout=15)
                    assert events.get(timeout=3) == ('desktop-activate', 'show' if show else 'open')
                try:
                    with ProfileLock(profile):
                        raise AssertionError('Document lock was not held')
                except RuntimeError:
                    pass
            with ProfileLock(profile): pass
        finally:
            primary.close()
        again = WindowsDesktopChannel(profile, events)
        try:
            assert again.claim()
        finally:
            again.close()
    print('PASS: Win32 cross-process activation, OPEN/SHOW, separate document lock, restart')


if __name__ == '__main__': main()
