"""Exercise two actual graphical launches, browser activation and SIGTERM in Xvfb.
All files and ports are isolated; no user profile is accessed.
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
from runtime_profile import ProfileLock, save_profile


def wait_for(test, seconds=15):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        try:
            value = test()
            if value: return value
        except (OSError, ValueError): pass
        time.sleep(.1)
    raise AssertionError('Timeout waiting for expected desktop state')


def main():
    with tempfile.TemporaryDirectory(prefix='lg-activation-') as name:
        temp = Path(name); docs = temp/'Documents'; docs.mkdir()
        data = temp/'profile'; data.mkdir(); save_profile(data, docs)
        (docs/'document.txt').write_text('must survive')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        bindir = temp/'bin'; bindir.mkdir()
        stub = bindir/'xdg-open'
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$LG_TEST_BROWSER_LOG"\n'); stub.chmod(0o755)
        log = temp/'browser.log'
        env = dict(os.environ, PATH=str(bindir)+os.pathsep+os.environ['PATH'], LG_TEST_BROWSER_LOG=str(log))
        args = [sys.executable, str(ROOT/'libreged_launcher.py'), '--desktop', '--browser', '--no-tray', '--data', str(data), '--port', str(port)]
        # Second regular launch requests OPEN, not SHOW.
        duplicate = [arg for arg in args if arg != '--no-tray']
        def browser_count(): return len(log.read_text().splitlines()) if log.exists() else 0
        def engine_ready():
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap', timeout=.3) as reply:
                return reply.status == 200
        def lock_free():
            try:
                with ProfileLock(data): return True
            except RuntimeError: return False
        for iteration in range(2):
            primary = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL)
            try:
                wait_for(engine_ready)
                wait_for(lambda: browser_count() >= iteration + 1)
                assert not lock_free()
                before = browser_count()
                secondary = subprocess.run(duplicate, env=env, timeout=5, capture_output=True, text=True)
                assert secondary.returncode == 0, secondary.stderr
                time.sleep(.8)
                assert browser_count() == before, 'Automatic fallback unexpectedly opened another tab' 
                assert primary.poll() is None
                assert not lock_free()
                assert all(line == f'http://127.0.0.1:{port}/' for line in log.read_text().splitlines())
                primary.send_signal(signal.SIGTERM)
                assert primary.wait(timeout=15) == 0
                wait_for(lock_free)
                with socket.socket() as probe:
                    assert probe.connect_ex(('127.0.0.1',port)) != 0
                assert (docs/'document.txt').read_text() == 'must survive'
            finally:
                if primary.poll() is None:
                    primary.terminate()
                    primary.wait(timeout=15)
        print('PASS: fallback opens once per engine startup; duplicate launch shows controller; one profile lock; SIGTERM stops both processes; restart preserves documents')


if __name__ == '__main__': main()
