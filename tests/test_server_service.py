import json
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from server_service import prepare, check, linux_unit, require_network, require_mount
from runtime_profile import save_profile, ProfileLock
from server import WEB


class ServiceTests(unittest.TestCase):
    def test_unit(self):
        unit = linux_unit('/tmp/space $ %', 'libreged', '/opt/LibreGED NG/LibreGED-NG')
        self.assertIn('User=libreged', unit)
        self.assertIn('space $$ %%', unit)
        self.assertIn('--server-service', unit)
        with self.assertRaises(ValueError): linux_unit('/tmp/data','root','/bin/true')
        with self.assertRaises(ValueError): linux_unit('/tmp/data','x\nUser=root','/bin/true')

    @unittest.skipUnless(sys.platform == 'linux','Linux mount check')
    def test_missing_mount_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): require_mount(tmp,tmp)

    def test_unconfigured_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); data=base/'data'; data.mkdir()
            with self.assertRaises(ValueError): require_network(data,WEB)
            docs=base/'docs'; docs.mkdir(); save_profile(data,docs,{'mode':'local'})
            with self.assertRaises(ValueError): check(data,WEB)
            result=subprocess.run([sys.executable,'libreged_launcher.py','--server-service','--data',str(data)],capture_output=True,timeout=10)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse((data/'ged.sqlite3').exists())

    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL required')
    def test_headless_tls_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); docs=base/'docs'; docs.mkdir(); (docs/'document.txt').write_text('test')
            data=base/'data'; cert=base/'cert.pem'; key=base/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
            payload=dict(root=str(docs),hostname='ged.example.test',cert=str(cert),key=str(key),password='test-password-123',confirmation='test-password-123')
            prepare(data,WEB,payload,port)
            self.assertNotIn(payload['password'],(data/'profile.json').read_text())
            with self.assertRaises(ValueError): prepare(data,WEB,payload,port)
            check(data,WEB)
            for _ in range(2):
                proc=subprocess.Popen([sys.executable,'libreged_launcher.py','--server-service','--data',str(data)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                try:
                    context=ssl.create_default_context(cafile=str(cert))
                    for i in range(100):
                        try:
                            with urllib.request.urlopen(f'https://localhost:{port}/api/native/health',context=context,timeout=1) as r:
                                self.assertEqual(json.load(r)['app'],'LibreGED NG')
                            break
                        except OSError:
                            if proc.poll() is not None: self.fail('engine exited')
                            time.sleep(.1)
                    else: self.fail('HTTPS not ready')
                    with self.assertRaises(RuntimeError):
                        with ProfileLock(data): pass
                finally:
                    proc.terminate(); proc.wait(timeout=15)
                with ProfileLock(data): pass
            self.assertTrue((data/'ged.sqlite3').exists())
            self.assertEqual((docs/'document.txt').read_text(),'test')
