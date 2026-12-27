#!/usr/bin/env python3
"""Exercise a source or native distribution on loopback with isolated data."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def run(command, require_frozen):
    report = json.loads(subprocess.check_output([*command, '--self-check'], cwd=ROOT.parent, text=True, timeout=30))
    if report['frozen'] != require_frozen or not report['crypto'] or not report['resources']:
        raise RuntimeError('Unexpected self-check: ' + str(report))
    with tempfile.TemporaryDirectory(prefix='libreged-distribution-') as name:
        temp = Path(name).resolve()
        docs = temp / 'Documents de test'; docs.mkdir()
        (docs / 'document.txt').write_text('LibreGED test distribution', encoding='utf-8')
        data = temp / 'profile'
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for first in (True, False):
            # Select a candidate port, then ensure the actual server owns it via bootstrap/root checks.
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
            args = ['--no-browser', '--data', str(data), '--port', str(port)]
            # Use the same inherited stop pipe as the Windows graphical launcher.
            if sys.platform == 'win32': args += ['--desktop-ui', '--desktop-pipe']
            if first:
                args += ['--root', str(docs)]
            env = dict(os.environ, PYTHONUNBUFFERED='1')
            with (temp / 'launch.log').open('w+', encoding='utf-8') as log:
                proc = subprocess.Popen([*command, *args], cwd=temp, env=env, stdout=log, stderr=subprocess.STDOUT,
                                        stdin=subprocess.PIPE if sys.platform == 'win32' else subprocess.DEVNULL)
                try:
                    origin = f'http://127.0.0.1:{port}/'
                    deadline = time.monotonic() + 25
                    while time.monotonic() < deadline:
                        if proc.poll() is not None:
                            break
                        try:
                            with opener.open(origin+'api/bootstrap', timeout=.5) as response:
                                info = json.load(response)
                            if info.get('version') == report['version'] and info.get('root') and Path(info['root']).samefile(docs):
                                break
                        except (OSError, ValueError):
                            pass
                        time.sleep(.15)
                    else:
                        raise RuntimeError('Engine startup timeout')
                    if proc.poll() is not None:
                        log.seek(0); raise RuntimeError(log.read())
                    for asset in ('', 'app.js', 'manifest.webmanifest', 'assets/pwa-192.png'):
                        try:
                            with opener.open(origin+asset, timeout=5) as response:
                                assert response.status == 200 and response.read(64), asset
                        except urllib.error.HTTPError as exc:
                            raise RuntimeError(f'Bundled resource {asset or "/"}: HTTP {exc.code}: {exc.read(500)!r}') from exc
                    assert Path(json.loads((data/'profile.json').read_text(encoding='utf-8'))['root']).samefile(docs)
                    assert (docs/'document.txt').read_text(encoding='utf-8') == 'LibreGED test distribution'
                    print('PASS:', 'first launch' if first else 'persistent restart', flush=True)
                finally:
                    if proc.poll() is None:
                        if sys.platform == 'win32':
                            proc.stdin.write(b'QUIT\n'); proc.stdin.flush(); proc.stdin.close()
                        else:
                            proc.terminate()
                        try:
                            code = proc.wait(timeout=20)
                        except subprocess.TimeoutExpired:
                            proc.kill(); proc.wait(timeout=5)  # isolated disposable test only
                            raise RuntimeError('Graceful test engine shutdown timed out')
                        if sys.platform == 'win32' and code != 0:
                            raise RuntimeError(f'Graceful Windows shutdown failed: {code}')
    print('PASS: distribution self-check, assets, profile and document intact', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary', type=Path, help='Native executable; omit to test source launcher')
    args = p.parse_args()
    run([str(args.binary.resolve())] if args.binary else [sys.executable, str(ROOT/'libreged_launcher.py')], bool(args.binary))


if __name__ == '__main__':
    main()
