"""Disposable Windows CI installation, uninstall and reinstall with data checks.
Not intended for a user's real Windows installation.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def wait_for(test, seconds=30):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        try:
            value=test()
            if value: return value
        except (OSError,ValueError):pass
        time.sleep(.15)
    raise RuntimeError('Timed out waiting for installation or engine state')


def check_engine(exe, data, docs, first, log):
    from runtime_profile import ProfileLock
    from desktop_windows import INSTALL_MUTEX
    import win32event
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    cmd=[str(exe),'--no-browser','--desktop-ui','--desktop-pipe','--data',str(data),'--port',str(port)]
    if first:cmd+=['--root',str(docs)]
    with log.open('wb') as stream:
        proc=subprocess.Popen(cmd, stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT)
        try:
            def ready():
                if proc.poll() is not None:raise RuntimeError('Installed engine exited: '+log.read_text(encoding='utf-8',errors='replace'))
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap',timeout=.5) as reply:
                    info=json.load(reply)
                return info.get('version') and Path(info.get('root','')).resolve()==docs.resolve()
            wait_for(ready)
            guard=win32event.OpenMutex(0x00100000,False,INSTALL_MUTEX)
            guard.Close()
            assert (docs/'document.txt').read_text(encoding='utf-8')=='data must survive'
            assert (data/'ged.sqlite3').is_file()
        finally:
            if proc.poll() is None:
                proc.stdin.write(b'QUIT\n');proc.stdin.flush();proc.stdin.close()
                try:code=proc.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.wait();raise RuntimeError('Installed engine failed graceful stop')
                assert code==0, code
            elif not proc.stdin.closed:proc.stdin.close()
    with ProfileLock(data):pass
    with socket.socket() as probe:assert probe.connect_ex(('127.0.0.1',port))!=0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--installer',type=Path,required=True)
    args=p.parse_args()
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true':
        p.error('Only run on a disposable Windows GitHub Actions runner')
    installer=args.installer.resolve()
    with tempfile.TemporaryDirectory(prefix='lg-win-install-') as name:
        temp=Path(name).resolve(); install=temp/'Installed application';data=temp/'profile';docs=temp/'Documents';docs.mkdir()
        (docs/'document.txt').write_text('data must survive',encoding='utf-8')
        exe=install/'LibreGED-NG.exe'
        def setup(tag):
            subprocess.run([str(installer),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',
                '/LANG=french',f'/DIR={install}',f'/LOG={temp/(tag+".log")}'],check=True,timeout=180)
            assert exe.is_file() and (install/'LibreGED.exe').is_file() and (install/'_internal').is_dir()
            assert (install/'_internal/LICENSE').is_file()
            assert (install/'_internal/THIRD_PARTY_NOTICES.md').is_file()
            assert (install/'_internal/legal/build-inventory.json').is_file()
            report=json.loads(subprocess.check_output([str(exe),'--self-check'],text=True,timeout=30))
            assert all(report.get(k) is True for k in ('frozen','win32_modules','crypto','resources'))
        def uninstall():
            uninstaller=next(install.glob('unins*.exe'))
            subprocess.run([str(uninstaller),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],check=True,timeout=180)
            wait_for(lambda:not exe.exists() and not (install/'LibreGED.exe').exists(),60)
            assert (data/'profile.json').is_file() and (data/'ged.sqlite3').is_file()
            assert (docs/'document.txt').read_text(encoding='utf-8')=='data must survive'
        setup('first-install')
        check_engine(exe,data,docs,True,temp/'first-engine.log')
        print('PASS: silent installation, installed engine and graceful stop',flush=True)
        uninstall()
        print('PASS: uninstall preserves documents and profile',flush=True)
        setup('reinstall')
        check_engine(exe,data,docs,False,temp/'second-engine.log')
        print('PASS: reinstall reuses the existing profile and documents',flush=True)
        uninstall()
    print('PASS: disposable Windows installer smoke',flush=True)


if __name__=='__main__':main()
