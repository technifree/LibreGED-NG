"""Interactive Windows desktop integration smoke; only temporary data is used.
Run from an ordinary Windows GUI session, not a headless CI runner.
"""
import argparse
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def wait_for(test, seconds=30):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        try:
            value = test()
            if value: return value
        except (OSError, ValueError): pass
        time.sleep(.15)
    raise AssertionError('Timeout waiting for expected Windows desktop state')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary', type=Path, help='Console LibreGED-NG.exe or GUI LibreGED.exe')
    args = p.parse_args()
    if sys.platform != 'win32': p.error('Windows-only interactive test')
    import win32gui, win32process, win32con
    from desktop_window import DesktopWindow
    from runtime_profile import ProfileLock, save_profile
    command = [str(args.binary.resolve())] if args.binary else [sys.executable,str(ROOT/'libreged_launcher.py')]
    with tempfile.TemporaryDirectory(prefix='lg-win-window-') as name:
        temp=Path(name).resolve(); docs=temp/'Documents'; docs.mkdir(); data=temp/'profile'; data.mkdir()
        (docs/'document.txt').write_text('must survive', encoding='utf-8'); save_profile(data,docs)
        view=DesktopWindow(data)
        print('Desktop diagnostic:', view.diagnostic(), flush=True)
        assert view.browser, 'A supported installed browser is required'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        base=[*command,'--desktop','--data',str(data),'--port',str(port)]
        primary=subprocess.Popen(base+['--no-tray'], stdin=subprocess.DEVNULL)
        def close_controller():
            # Never post WM_CLOSE to a browser or another user's controller.
            def visit(hwnd,_):
                if win32process.GetWindowThreadProcessId(hwnd)[1]==primary.pid and win32gui.GetWindowText(hwnd)=='LibreGED NG':
                    win32gui.PostMessage(hwnd,win32con.WM_CLOSE,0,0)
                return True
            win32gui.EnumWindows(visit,None)
        try:
            def ready():
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap',timeout=.5) as response:
                    return response.status==200
            wait_for(ready)
            first=wait_for(view.windows._matching)
            assert len(first)==1, first
            win32gui.ShowWindow(first[0],win32con.SW_MINIMIZE)
            for _ in range(5): subprocess.run(base,check=True,timeout=15)
            wait_for(lambda:not win32gui.IsIconic(first[0]))
            time.sleep(.5)
            assert view.windows._matching()==first, view.windows._matching()
            print('PASS: five duplicate launches retain the same dedicated window and restore it',flush=True)
            if win32gui.GetForegroundWindow()!=first[0]:
                print('NOTE: Windows declined foreground focus; check manually via notification icon.',flush=True)
            view.windows.close(); wait_for(lambda:not view.windows.count()); assert ready()
            subprocess.run(base,check=True,timeout=15)
            second=wait_for(view.windows._matching); assert len(second)==1,second
            print('PASS: closing the window leaves the engine running; reopening creates one window',flush=True)
            close_controller()
            assert primary.wait(timeout=45)==0
            wait_for(lambda:not view.windows.count())
            with ProfileLock(data): pass
            with socket.socket() as probe: assert probe.connect_ex(('127.0.0.1',port))!=0
            assert (docs/'document.txt').read_text(encoding='utf-8')=='must survive'
            print('PASS: graceful quit closes window and engine; port, lock and document verified',flush=True)
        finally:
            if primary.poll() is None:
                close_controller()
                try: primary.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    # Only this disposable test controller; inherited pipe EOF
                    # stops its engine. Never terminate production processes.
                    primary.terminate(); primary.wait(timeout=10)
            view.windows.close()


if __name__=='__main__': main()
