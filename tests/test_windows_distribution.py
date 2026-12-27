"""Portable unit tests for Windows-specific launch/build contracts + pipe integration."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest.mock import Mock, patch

from desktop_stop import watch_parent
from desktop_windows import WindowsWindows, same_profile_args
from desktop_launcher import request_engine_stop
from desktop_window import DesktopWindow
from runtime_profile import ProfileLock
import distribution_runtime

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('lg_windows_build', ROOT/'packaging/build_windows.py')
pack = importlib.util.module_from_spec(spec); spec.loader.exec_module(pack)


class WindowsContracts(unittest.TestCase):
    def test_exact_private_profile_and_loopback_app(self):
        with tempfile.TemporaryDirectory(prefix='test profile ') as d:
            p = Path(d)/'desktop-browser'
            exact = '--user-data-dir='+str(p)
            app = '--app=http://127.0.0.1:8765/'
            self.assertTrue(same_profile_args(['msedge.exe', exact, app], p))
            for args in ([exact], [app], [exact+'2', app], [exact, '--app=https://example.com/'],
                         [exact, app, '--type=renderer'], [exact, exact, app], [exact, app, '--app=http://127.0.0.1:9000/']):
                self.assertFalse(same_profile_args(args,p),args)

    def test_windows_window_detection_and_no_linux_flags(self):
        with tempfile.TemporaryDirectory() as name:
            with patch('desktop_window.sys.platform','win32'), \
                    patch.object(WindowsWindows,'supported',return_value=True), \
                    patch('desktop_windows.browser_candidates',return_value=iter(['msedge.exe'])):
                view=DesktopWindow(name)
                self.assertEqual(view.diagnostic()['mode'],'application')
                self.assertEqual(view.browser,'msedge.exe')
                with patch.object(view,'_prepare_profile'), patch('desktop_window.subprocess.Popen') as spawn:
                    view._launch('http://127.0.0.1:8765/')
                    args=spawn.call_args.args[0]
                    self.assertIn('--user-data-dir='+str(view.profile),args)
                    self.assertIn('--app=http://127.0.0.1:8765/',args)
                    self.assertFalse(any(x.startswith(('--class=','--ozone-platform=','--no-sandbox')) for x in args))

    def test_gui_executable_uses_console_sibling(self):
        with patch.object(sys,'frozen',True,create=True), patch.object(sys,'platform','win32'), \
                patch.object(sys,'executable',str(ROOT/'LibreGED.exe')):
            self.assertEqual(distribution_runtime.console_executable(),str(ROOT/'LibreGED-NG.exe'))
            self.assertEqual(distribution_runtime.companion_command(ROOT)[0],str(ROOT/'LibreGED-NG.exe'))

    def test_stop_request_does_not_terminate_windows_engine(self):
        child=Mock(); child.poll.return_value=None; child.stdin.closed=False
        request_engine_stop(child,True)
        child.stdin.write.assert_called_once_with('QUIT\n')
        child.stdin.close.assert_called_once()
        child.terminate.assert_not_called(); child.send_signal.assert_not_called()

    def test_pipe_quit_and_eof(self):
        for command in (b'QUIT\r\n', b''):
            r,w=os.pipe()
            with os.fdopen(r,'rb',buffering=0) as reader, os.fdopen(w,'wb',buffering=0) as writer:
                event=watch_parent(reader)
                writer.write(b'IGNORED\n')
                self.assertFalse(event.wait(.05))
                if command: writer.write(command)
                else: writer.close()
                self.assertTrue(event.wait(2))

    def test_window_pe_headers_and_installer_contract(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)/'test.exe'
            data=bytearray(256); data[:2]=b'MZ';struct.pack_into('<I',data,60,64)
            data[64:68]=b'PE\0\0';struct.pack_into('<H',data,68,0x8664)
            struct.pack_into('<H',data,88,0x20b);struct.pack_into('<H',data,156,2)
            path.write_bytes(data);self.assertEqual(pack.pe_info(path),(0x8664,2))
            path.write_bytes(b'not an executable')
            with self.assertRaises(ValueError):pack.pe_info(path)
        script=(ROOT/'packaging/windows.iss').read_text(encoding='utf-8-sig')
        for text in ('PrivilegesRequired=lowest','ArchitecturesAllowed=x64os','CloseApplications=no',
                     'RestartApplications=no','AppMutex=Local\\LibreGED.NG.Running.v1',
                     'DefaultDirName={localappdata}\\Programs\\LibreGED NG','Parameters: "--recovery"'):
            self.assertIn(text,script)
        self.assertNotIn('[UninstallDelete]',script)
        self.assertNotIn('ged.sqlite3',script)

    def test_package_failure_preserves_previous_installer(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);output=root/'output';output.mkdir();bundle=root/'bundle';bundle.mkdir()
            file=output/f'LibreGED-NG-{pack.VERSION}-windows-x64-setup.exe';file.write_bytes(b'previous')
            with patch.object(pack.subprocess,'run',side_effect=subprocess.CalledProcessError(1,'iscc')):
                with self.assertRaises(subprocess.CalledProcessError):pack.build(bundle,output,root/'ISCC.exe')
            self.assertEqual(file.read_bytes(),b'previous')
            self.assertEqual(list(output.iterdir()),[file])
            def compile_fake(args,**kw):
                target=Path(next(a.split('=',1)[1] for a in args if a.startswith('/DPackageOutput=')))
                (target/file.name).write_bytes(b'new')
            with patch.object(pack.subprocess,'run',side_effect=compile_fake):
                self.assertEqual(pack.build(bundle,output,root/'ISCC.exe'),file)
            self.assertEqual(file.read_bytes(),b'new')
            self.assertIn(hashlib.sha256(b'new').hexdigest(),(output/(file.name+'.sha256')).read_text())


class StopPipeIntegration(unittest.TestCase):
    def test_owned_engine_stop_preserves_profile(self):
        with tempfile.TemporaryDirectory(prefix='lg-stop-') as name:
            temp=Path(name).resolve(); docs=temp/'docs';docs.mkdir();data=temp/'data'
            (docs/'test.txt').write_text('keep',encoding='utf-8')
            with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
            args=[sys.executable,str(ROOT/'libreged_launcher.py'),'--desktop-ui','--desktop-pipe',
                  '--no-browser','--root',str(docs),'--data',str(data),'--port',str(port)]
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                until=time.monotonic()+15
                while time.monotonic()<until:
                    self.assertIsNone(proc.poll())
                    try:
                        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/bootstrap',timeout=.3) as reply:
                            if json.load(reply).get('root')==str(docs.resolve()):break
                    except (OSError,ValueError):pass
                    time.sleep(.1)
                else:self.fail('Engine startup timeout')
                proc.stdin.write(b'QUIT\n');proc.stdin.flush();proc.stdin.close()
                self.assertEqual(proc.wait(timeout=20),0)
                with ProfileLock(data):pass
                with socket.socket() as probe:self.assertNotEqual(probe.connect_ex(('127.0.0.1',port)),0)
                self.assertEqual((docs/'test.txt').read_text(encoding='utf-8'),'keep')
                self.assertTrue((data/'profile.json').is_file())
            finally:
                if proc.stdin and not proc.stdin.closed:proc.stdin.close()
                if proc.poll() is None:
                    try:proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()

    def test_parent_eof_cancels_setup_without_saving_profile(self):
        with tempfile.TemporaryDirectory(prefix='lg-stop-setup-') as name:
            data=Path(name)/'data'
            proc=subprocess.Popen([sys.executable,str(ROOT/'libreged_launcher.py'),'--desktop-ui',
                '--desktop-pipe','--data',str(data)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
            try:
                messages=queue.Queue()
                def read():
                    for line in proc.stdout:messages.put(line)
                reader=threading.Thread(target=read,daemon=True);reader.start()
                until=time.monotonic()+15
                while time.monotonic()<until:
                    try: line=messages.get(timeout=.25)
                    except queue.Empty:continue
                    if line.startswith('Première configuration / First-time setup : '):break
                else:self.fail('Setup startup timeout')
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=15),0)
                reader.join(timeout=3)
                self.assertFalse((data/'profile.json').exists())
                with ProfileLock(data):pass
            finally:
                if not proc.stdin.closed:proc.stdin.close()
                if proc.poll() is None:
                    try:proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                proc.stdout.close()


if __name__=='__main__':unittest.main()
