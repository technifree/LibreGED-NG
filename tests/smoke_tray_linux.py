"""Real Tk/source-engine exercise with simulated XEmbed notifications.
This does not validate the actual pystray/X11 adapter or a desktop panel.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os
import socket
import tempfile
import threading
import time
import tkinter as tk
import urllib.request
from unittest.mock import patch
from companion import companion as ui
from runtime_profile import save_profile, ProfileLock
from desktop_launcher import run


class SimulatedTray:
    instance=None
    def __init__(self, events, image_path, french):
        self.events=events
        self.cancelled=threading.Event()
        type(self).instance=self
    def start(self):
        self.events.put(('tray-ready',None))
        return True
    def stop(self):
        self.cancelled.set()


def exercise(loss):
    with tempfile.TemporaryDirectory(prefix='lg-tray-test-') as name:
        temp=Path(name); docs=temp/'Documents';docs.mkdir();data=temp/'profile';data.mkdir();save_profile(data,docs)
        (docs/'test.txt').write_text('test')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        bin_dir=temp/'bin';bin_dir.mkdir();open_stub=bin_dir/'xdg-open';open_stub.write_text('#!/bin/sh\nexit 0\n');open_stub.chmod(0o755)
        actual_tk=tk.Tk;actual_button=ui._button;buttons=[];result=[];deadline=time.monotonic()+15
        SimulatedTray.instance=None
        def button(*a,**k):
            widget=actual_button(*a,**k);buttons.append(widget);return widget
        def tk_factory(*a,**k):
            root=actual_tk(*a,**k)
            def check():
                tray=SimulatedTray.instance
                if tray is not None and not result and root.state()=='withdrawn':
                    result.append('hidden')
                    if loss:tray.events.put(('tray-lost',None))
                    else:tray.events.put(('tray-action','controller'))
                elif result==['hidden']:
                    if loss and root.state()=='normal':
                        result.append('fallback');buttons[1].invoke();return
                    if not loss:
                        if root.state()=='normal':
                            result.append('controller');buttons[0].invoke()
                            tray.events.put(('tray-action','quit'));return
                if time.monotonic()>deadline:
                    result.append('timeout');root.destroy();return
                root.after(100,check)
            root.after(100,check);return root
        with patch.dict(os.environ,{'PATH':str(bin_dir)+os.pathsep+os.environ['PATH']}), patch.object(tk,'Tk',side_effect=tk_factory), patch.object(ui,'_button',side_effect=button), patch('desktop_preferred_tray.Tray',SimulatedTray):
            assert run(['--browser','--data',str(data),'--port',str(port)])==0
        assert result==['hidden','fallback' if loss else 'controller'],result
        assert SimulatedTray.instance.cancelled.is_set()
        with ProfileLock(data):pass
        assert (docs/'test.txt').read_text()=='test'
        print('PASS: simulated tray '+('disappearance restores controller' if loss else 'click opens controller and quits real engine'))


if __name__=='__main__':
    exercise(False)
    exercise(True)
