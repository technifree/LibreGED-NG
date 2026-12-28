import json
import socket
import ssl
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from server import WEB, main
from server_setup_cli import provision
from runtime_profile import ProfileLock
from windows_server_service import service_arguments
import importlib.util

spec=importlib.util.spec_from_file_location('server_smoke',Path(__file__).resolve().parents[1]/'packaging/smoke_server_native.py')
smoke=importlib.util.module_from_spec(spec); spec.loader.exec_module(smoke)

class ManagedServiceTests(unittest.TestCase):
    def test_absolute_profile_required(self):
        with self.assertRaises(ValueError): service_arguments('relative/profile')
        self.assertEqual(service_arguments(Path.cwd()/'a b')[:3],['--installed','--server-service','--data'])

    def test_threaded_service_stop_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve(); docs=base/'docs'; docs.mkdir(); (docs/'document.txt').write_text('test')
            smoke.make_cert(base); data=base/'Data'
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
            provision(data,WEB,dict(root=str(docs),hostname=smoke.HOST,cert=str(base/'cert.pem'),key=str(base/'key.pem'),password='test-password-123',confirmation='test-password-123'),port)
            context=ssl.create_default_context(cafile=str(base/'cert.pem'))
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context))
            for _ in range(2):
                stop=threading.Event(); errors=[]
                def engine():
                    try: main(service_arguments(data),service_stop_event=stop)
                    except BaseException as exc: errors.append(exc)
                worker=threading.Thread(target=engine,daemon=True); worker.start()
                try:
                    for i in range(100):
                        if errors: raise errors[0]
                        try:
                            req=urllib.request.Request(f'https://127.0.0.1:{port}/api/native/health',headers={'Host':f'{smoke.HOST}:{port}'})
                            with opener.open(req,timeout=1) as r: self.assertEqual(json.load(r)['app'],'LibreGED NG')
                            break
                        except OSError: time.sleep(.1)
                    else: self.fail('HTTPS startup timeout')
                finally:
                    stop.set(); worker.join(20)
                self.assertFalse(worker.is_alive(),'graceful shutdown timed out')
                self.assertFalse(errors)
                with ProfileLock(data): pass
            self.assertEqual((docs/'document.txt').read_text(),'test')
