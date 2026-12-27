"""Real installed Chromium-compatible browser + X11 + isolated engine smoke test.
Run in a disposable Xvfb/Openbox session or on the target X11 desktop as a normal
user. No existing LibreGED profile or ordinary browser profile is used.
"""
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from desktop_window import DesktopWindow
from runtime_profile import ProfileLock, save_profile
from Xlib import X, display


def wait_for(test, seconds=20):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        try:
            value = test()
            if value: return value
        except (OSError, ValueError): pass
        time.sleep(.1)
    raise AssertionError('Timeout waiting for expected desktop state')


def ids(view):
    d = display.Display()
    try:
        return [w.id for w in view.windows._matching(d)]
    finally:
        d.close()


def active():
    d = display.Display()
    try:
        p = d.screen().root.get_full_property(d.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
        return int(p.value[0]) if p is not None and len(p.value) else 0
    finally:
        d.close()


def main():
    with tempfile.TemporaryDirectory(prefix='lg-window-smoke-') as name:
        temp = Path(name); docs = temp/'Documents'; docs.mkdir(); data = temp/'profile'; data.mkdir()
        save_profile(data, docs)
        (docs/'document.txt').write_text('must survive')
        view = DesktopWindow(data)
        print('Desktop diagnostic:', view.diagnostic(), flush=True)
        assert view.browser, 'A supported browser and EWMH X11 window manager are required' 
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        bin_dir = temp/'bin'; bin_dir.mkdir(); stub = bin_dir/'xdg-open'
        stub.write_text('#!/bin/sh\ntouch "$LG_FALLBACK_LOG"\n'); stub.chmod(0o755)
        env = dict(os.environ, PATH=str(bin_dir)+os.pathsep+os.environ['PATH'], LG_FALLBACK_LOG=str(temp/'fallback'))
        base = [sys.executable, str(ROOT/'libreged_launcher.py'), '--desktop', '--data', str(data), '--port', str(port)]
        primary = subprocess.Popen(base+['--no-tray'], env=env, stdin=subprocess.DEVNULL)
        try:
            def ready():
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap', timeout=.3) as reply:
                    return reply.status == 200
            wait_for(ready)
            first = wait_for(lambda: ids(view))
            assert len(first)==1, first
            subprocess.run(base+['--no-tray'], env=env, check=True, timeout=5)
            for _ in range(5):
                subprocess.run(base, env=env, check=True, timeout=5)
            wait_for(lambda: active()==first[0])
            time.sleep(.5)
            assert ids(view)==first, ids(view)
            print('PASS: five duplicate launches keep and focus the same real application window', flush=True)
            view.windows.close()
            wait_for(lambda: not ids(view))
            assert ready()
            subprocess.run(base, env=env, check=True, timeout=5)
            second = wait_for(lambda: ids(view))
            assert len(second)==1, second
            time.sleep(.4)
            assert ids(view)==second
            print('PASS: closing the window leaves the engine running; reopening creates one window', flush=True)
            primary.send_signal(signal.SIGTERM)
            assert primary.wait(timeout=20)==0
            wait_for(lambda: not ids(view))
            with ProfileLock(data): pass
            with socket.socket() as probe:
                assert probe.connect_ex(('127.0.0.1',port)) != 0
            assert (docs/'document.txt').read_text()=='must survive'
            assert not (temp/'fallback').exists()
            print('PASS: quit closes dedicated window and engine; port, lock and documents verified', flush=True)
        finally:
            if primary.poll() is None:
                primary.terminate(); primary.wait(timeout=20)
            view.windows.close()


if __name__ == '__main__': main()
