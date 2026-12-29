#!/usr/bin/env python3
"""Exercise a source or native distribution on loopback with isolated data."""
import argparse
import json
import os
import platform
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def startup_timeout():
    # Intel hosted macOS runners can take over a minute to start the engine.
    return 120 if sys.platform == 'darwin' and platform.machine() == 'x86_64' else 25


def startup_diagnostic(proc, log, data, port, elapsed, last_error):
    log.flush()
    log.seek(0)
    engine_log = log.read()[-12000:]
    try:
        profile_log = (data / 'libreged.log').read_text(encoding='utf-8', errors='replace')[-12000:]
    except OSError as exc:
        profile_log = f'Unavailable: {exc}'
    return (f'Engine startup failed after {elapsed:.1f}s; port={port}; '
            f'pid={proc.pid}; returncode={proc.poll()}; last probe={last_error}\n'
            f'--- process output ---\n{engine_log or "(empty)"}\n'
            f'--- engine log ---\n{profile_log or "(empty)"}')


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
                    started = time.monotonic()
                    budget = startup_timeout()
                    deadline = started + budget
                    last_error = 'No response yet'
                    print(f'Waiting for engine: port={port}, timeout={budget}s, first={first}', flush=True)
                    while time.monotonic() < deadline:
                        if proc.poll() is not None:
                            break
                        try:
                            with opener.open(origin+'api/bootstrap', timeout=.5) as response:
                                info = json.load(response)
                            if info.get('version') == report['version'] and info.get('root') and Path(info['root']).samefile(docs):
                                break
                            last_error = f'Unexpected bootstrap: version={info.get("version")!r}, root={info.get("root")!r}'
                        except (OSError, ValueError) as exc:
                            last_error = repr(exc)
                        time.sleep(.15)
                    else:
                        raise RuntimeError(startup_diagnostic(proc, log, data, port, time.monotonic()-started, last_error))
                    if proc.poll() is not None:
                        raise RuntimeError(startup_diagnostic(proc, log, data, port, time.monotonic()-started, last_error))
                    print(f'Engine ready in {time.monotonic()-started:.1f}s', flush=True)
                    for asset in ('', 'app.js', 'manifest.webmanifest', 'assets/pwa-192.png'):
                        try:
                            with opener.open(origin+asset, timeout=5) as response:
                                assert response.status == 200 and response.read(64), asset
                        except urllib.error.HTTPError as exc:
                            raise RuntimeError(f'Bundled resource {asset or "/"}: HTTP {exc.code}: {exc.read(500)!r}') from exc
                    with opener.open(origin+'api/legal',timeout=5) as response:
                        legal=json.load(response)['documents']
                    for title in ('LICENSE','THIRD_PARTY_NOTICES.md'):
                        item=next(x for x in legal if x['title']==title)
                        with opener.open(origin+'api/legal/document?id='+str(item['id']),timeout=5) as response:
                            notice=json.load(response)['text']
                        assert notice and (title!='LICENSE' or 'MIT License' in notice)
                    if require_frozen:
                        assert any('/' in x['title'] for x in legal), 'Bundled dependency notices missing'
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
