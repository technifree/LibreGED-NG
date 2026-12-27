"""First setup -> dedicated library, using a real browser in disposable X11.
Run as an ordinary user in an isolated Xvfb/Openbox session.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from smoke_desktop_window_linux import ROOT, DesktopWindow, wait_for, ids


def urls(log):
    if not log.exists(): return []
    return log.read_text().splitlines()


def main():
    with tempfile.TemporaryDirectory(prefix='lg-window-setup-') as name:
        temp=Path(name); data=temp/'profile'; docs=temp/'Documents'; docs.mkdir()
        (docs/'document.txt').write_text('must survive')
        view=DesktopWindow(data)
        assert view.browser, 'A supported Chromium browser and EWMH X11 window manager are required'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        bin_dir=temp/'bin'; bin_dir.mkdir(); stub=bin_dir/'xdg-open'
        stub.write_text('#!/bin/sh\ntouch "$LG_FALLBACK_LOG"\n'); stub.chmod(0o755)
        # Observe only the launch arguments of this isolated browser. The
        # wrapper then executes the real browser unchanged, with its sandbox.
        import shlex
        wrapper=bin_dir/'chromium'
        wrapper.write_text('#!/bin/sh\numask 077\nfor arg in "$@"; do case "$arg" in --app=*) printf "%s\\n" "${arg#--app=}" >> "$LG_APP_LOG";; esac; done\nexec '+shlex.quote(view.browser)+' "$@"\n')
        wrapper.chmod(0o755)
        log=temp/'app.log'
        env=dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ['PATH'],LG_FALLBACK_LOG=str(temp/'fallback'),LG_APP_LOG=str(log))
        args=[sys.executable,str(ROOT/'libreged_launcher.py'),'--desktop','--no-tray','--data',str(data),'--port',str(port)]
        child=subprocess.Popen(args,env=env,stdin=subprocess.DEVNULL)
        try:
            first=wait_for(lambda: ids(view)); assert len(first)==1
            address=wait_for(lambda: urls(log))[0]; origin,token=address.split('/#',1)
            request=urllib.request.Request(origin+'/api/finish',data=json.dumps({'mode':'local','root':str(docs),'create':False}).encode(),headers={'Origin':origin,'X-LibreGED-Setup':token,'Content-Type':'application/json'})
            with urllib.request.urlopen(request,timeout=10) as response:
                assert json.load(response)['ok']
            def ready():
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap',timeout=.3) as reply:
                    result=json.load(reply)
                    return result['root']==str(docs) and result['auth']
            wait_for(ready)
            wait_for(lambda: len(urls(log))==2)
            assert urls(log)[1]==f'http://127.0.0.1:{port}/'
            second=wait_for(lambda: ids(view)); assert len(second)==1
            time.sleep(.8); assert len(ids(view))==1
            assert not (temp/'fallback').exists()
            assert (docs/'document.txt').read_text()=='must survive'
            print('PASS: real first setup transitions to one dedicated library window',flush=True)
            child.send_signal(signal.SIGTERM); assert child.wait(timeout=20)==0
            wait_for(lambda: not ids(view))
        finally:
            if child.poll() is None:
                child.terminate(); child.wait(timeout=20)
            view.windows.close()


if __name__=='__main__': main()
