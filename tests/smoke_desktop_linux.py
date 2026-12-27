"""Exercise the real Tk controller and source engine in an isolated profile (Xvfb)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import os
import socket
import tempfile
import time
import tkinter as tk
import urllib.request
from unittest.mock import patch
from companion import companion as ui
from runtime_profile import save_profile, ProfileLock
from desktop_launcher import run

with tempfile.TemporaryDirectory(prefix='lg-desktop-test-') as name:
    temp=Path(name); docs=temp/'Documents';docs.mkdir();data=temp/'profile';data.mkdir();save_profile(data,docs)
    (docs/'test.txt').write_text('test')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    bin_dir=temp/'bin';bin_dir.mkdir();open_stub=bin_dir/'xdg-open';open_stub.write_text('#!/bin/sh\nexit 0\n');open_stub.chmod(0o755)
    os.environ['PATH']=str(bin_dir)+os.pathsep+os.environ['PATH']
    actual_tk=tk.Tk;actual_button=ui._button;buttons=[];result=[];deadline=time.monotonic()+15
    def button(*a,**k):
        widget=actual_button(*a,**k);buttons.append(widget);return widget
    def tk_factory(*a,**k):
        root=actual_tk(*a,**k)
        def check():
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap',timeout=.2) as response:
                    info=json.load(response)
                if info['root']==str(docs) and buttons[0].cget('state')=='normal':
                    result.append('ready');buttons[1].invoke();return
            except (OSError,ValueError,IndexError):pass
            if time.monotonic()>deadline:
                result.append('timeout');root.destroy();return
            root.after(100,check)
        root.after(100,check);return root
    with patch.object(tk,'Tk',side_effect=tk_factory),patch.object(ui,'_button',side_effect=button):
        assert run(['--browser','--data',str(data),'--port',str(port)])==0
    assert result==['ready'],result
    with ProfileLock(data):pass
    assert (docs/'test.txt').read_text()=='test'
    print('PASS: graphical controller starts and stops real engine, releases profile lock, preserves documents')
