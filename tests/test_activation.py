"""Atomic switching and offline rollback; real HTTP and HTTPS subprocesses."""
import http.client
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from activation import Activation, active_data, read_pointer, rollback_offline, backup_active
from backup_crypto import available
from runtime_profile import ProfileLock, write_profile, load_profile
from sauvegarde import backup, verify
from server import Application, Server
from setup_profile import AdminCredential, tls_context

BASE=Path(__file__).resolve().parents[1]


def profile(root,data,settings=None):
    root.mkdir();data.mkdir()
    app=Application(root,data,isolated_log=True)
    write_profile(data,{'schema':1,'root':str(root),'setup':settings or {'mode':'local'}})
    (root/'doc.txt').write_text('before',encoding='utf-8');app.store.index_file('doc.txt')
    app.backups.close();app.close_logs()


class ActivationFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve();self.root=self.base/'docs';self.data=self.base/'data';self.dest=self.base/'recovered'
        profile(self.root,self.data)
        self.archive=self.base/'backup.zip';backup(self.root,self.data,self.archive)
        (self.root/'doc.txt').write_text('after',encoding='utf-8')
        self.locks=ExitStack();self.addCleanup(self.locks.close);self.locks.enter_context(ProfileLock(self.data))
        self.app=Application(self.root,self.data,isolated_log=True)
        self.addCleanup(self.app.close_logs);self.addCleanup(self.app.backups.close)
        self.server=Server(('127.0.0.1',0),self.app);self.addCleanup(self.server.server_close)
        self.app.activation=Activation(self.data,self.server,self.locks,self.factory)
    def factory(self,root,data,old,settings):
        return Application(root,data,isolated_log=True)
    def recover(self,**payload):
        self.app.backups.recover({'action':'activate','archive':str(self.archive),'destination':str(self.dest),**payload})
        self.app.backups.worker.join(15);self.assertFalse(self.app.backups.worker.is_alive())
    def assert_original(self):
        self.assertIs(self.server.app,self.app)
        self.assertIsNone(read_pointer(self.data));self.assertEqual((self.root/'doc.txt').read_text(),'after')
        self.assertEqual(self.app.backups.recovery['state'],'error')
        self.assertFalse(self.server.maintenance.exclusive)
        self.assertFalse(self.app.backups.stop_event.is_set())
    def test_safety_backup_failure_never_commits(self):
        with patch('activation.backup',side_effect=OSError('simulated disk full')):self.recover()
        self.assert_original()
        self.assertEqual((self.dest/'Documents'/'doc.txt').read_text(),'before')
        self.assertEqual(self.app.backups.recovery['destination'],str(self.dest))
    def test_candidate_initialization_failure_never_commits(self):
        with patch.object(self.app.activation,'factory',side_effect=RuntimeError('simulated initialization failure')):self.recover()
        self.assert_original()
        self.assertEqual(len(list(Path(self.app.backups.config['directory']).glob('LibreGED-Securite-*.zip'))),1)
    def test_pointer_write_failure_never_commits(self):
        with patch('activation.commit_pointer',side_effect=OSError('simulated pointer write failure')):self.recover()
        self.assert_original()
        with ProfileLock(self.dest/'data'):pass
    def test_maintenance_rejects_all_new_requests_and_releases_gate_on_failure(self):
        entered=threading.Event();release=threading.Event()
        def fail_backup(*args,**kwargs):
            entered.set()
            if not release.wait(5):raise RuntimeError('test timeout')
            raise OSError('simulated disk full')
        runner=threading.Thread(target=self.server.serve_forever,daemon=True);runner.start()
        try:
            with patch('activation.backup',side_effect=fail_backup):
                self.app.backups.recover({'action':'activate','archive':str(self.archive),'destination':str(self.dest)})
                self.assertTrue(entered.wait(5))
                for method,route in [('GET','/api/bootstrap'),('POST','/api/mkdir')]:
                    c=http.client.HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=5)
                    try:
                        c.request(method,route,body='{}' if method=='POST' else None);r=c.getresponse();self.assertEqual(r.status,503);r.read()
                    finally:c.close()
                release.set();self.app.backups.worker.join(10)
                self.assertFalse(self.app.backups.worker.is_alive());self.assert_original()
                c=http.client.HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=5)
                try:c.request('GET','/api/bootstrap');r=c.getresponse();self.assertEqual(r.status,200);self.assertEqual(json.loads(r.read())['root'],str(self.root))
                finally:c.close()
        finally:
            release.set();self.server.shutdown();runner.join()
    def test_locked_protection_and_invalid_destination_rejected(self):
        self.app.backups.config['encrypted']=True
        with self.assertRaises(ValueError):self.app.backups.recover({'action':'activate','archive':str(self.archive),'destination':str(self.dest)})
        self.assertFalse(self.dest.exists());self.assertIsNone(read_pointer(self.data))
        self.app.backups.config['encrypted']=False
        with self.assertRaises(ValueError):self.app.backups.recover({'action':'activate','archive':str(self.archive),'destination':str(self.data/'nested')})
    def test_legacy_activation_unavailable(self):
        self.app.activation=None
        with self.assertRaises(ValueError):self.app.backups.recover({'action':'activate','archive':str(self.archive),'destination':str(self.dest)})
        self.assertFalse(self.dest.exists())


class RealActivationTest(unittest.TestCase):
    def exercise(self,network=False):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t).resolve();root=base/'docs';data=base/'data';target=base/'restored';archive=base/'original.zip'
            with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
            host='ged.example.test' if network else '127.0.0.1';scheme='https' if network else 'http';origin=f'{scheme}://{host}:{port}'
            settings={'mode':'local'};ctx=None;adminpw='Current-admin-2026';oldpw='Previous-admin-2026';backup_pw='Safety-backup-2026'
            if network:
                cert=base/'cert.pem';key=base/'key.pem'
                subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=ged.example.test','-addext','subjectAltName=DNS:ged.example.test,IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                ctx=ssl.create_default_context(cafile=str(cert));settings={'mode':'network','hostname':host,'https_cert':str(cert),'https_key':str(key),'port':port,'admin':AdminCredential.create(oldpw)}
            profile(root,data,settings)
            backup(root,data,archive)
            # The restored archive has an older admin password. Keep the current one.
            if network:
                settings['admin']=AdminCredential.create(adminpw)
                write_profile(data,{'schema':1,'root':str(root),'setup':settings})
            (root/'doc.txt').write_text('after',encoding='utf-8')
            proc=None;cookie='';csrf=''
            def call(path,payload=None,auth=True,with_csrf=True):
                c=(http.client.HTTPSConnection('127.0.0.1',port,context=ctx,timeout=5) if network else http.client.HTTPConnection('127.0.0.1',port,timeout=5))
                headers={'Host':f'{host}:{port}'}
                if auth and cookie:headers['Cookie']=cookie
                if payload is not None:
                    headers.update({'Origin':origin,'Content-Type':'application/json'})
                    if with_csrf:headers['X-LibreGED-CSRF']=csrf
                try:
                    c.request('GET' if payload is None else 'POST','/api/'+path,body=json.dumps(payload) if payload is not None else None,headers=headers)
                    r=c.getresponse();return r.status,json.loads(r.read()),r.getheader('Set-Cookie')
                finally:c.close()
            def start():
                nonlocal proc,cookie,csrf
                cookie='';csrf=''
                proc=subprocess.Popen([sys.executable,'server.py','--installed','--data',str(data),'--port',str(port),'--no-browser'],cwd=BASE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(100):
                    if proc.poll() is not None:raise AssertionError('server exited')
                    try:
                        if call('native/health')[0]==200:return
                    except (OSError,http.client.HTTPException):pass
                    time.sleep(.05)
                raise AssertionError('server not reachable')
            def stop():
                nonlocal proc
                if proc is not None:
                    if proc.poll() is None:proc.terminate();proc.wait(timeout=15)
                    proc=None
            def login():
                nonlocal cookie,csrf
                if network:
                    code,_,hdr=call('login',{'username':'admin','password':adminpw},auth=False);self.assertEqual(code,200);cookie=hdr.split(';')[0]
                code,res,hdr=call('bootstrap');self.assertEqual(code,200,res)
                if hdr:cookie=hdr.split(';')[0]
                csrf=res['csrf'];return res
            try:
                start();self.assertEqual(login()['root'],str(root));self.assertTrue(call('backups')[1]['activation_available'])
                if network and available():
                    cfg={'action':'configure','directory':str(base/'out'),'enabled':False,'frequency':'daily','hour':'22:00','retention':2,'encrypted':True,'password':backup_pw}
                    self.assertEqual(call('backups',cfg)[0],200)
                # Current engine and launch profile are locked.
                with self.assertRaises(RuntimeError):rollback_offline(data)
                payload={'action':'activate','archive':str(archive),'destination':str(target)} if network else {'action':'activate','archive':str(archive),'auto_destination':True}
                self.assertEqual(call('backups',payload,with_csrf=False)[0],403)
                old_cookie,old_csrf=cookie,csrf
                self.assertEqual(call('backups',payload)[0],200)
                for _ in range(300):
                    ptr=read_pointer(data)
                    if ptr:
                        if not network:target=Path(ptr['data']).parent
                        code,body,_=call('bootstrap')
                        if code==503:time.sleep(.03);continue
                        if network:self.assertEqual(code,401)
                        else:self.assertEqual(body['root'],str(target/'Documents'))
                        break
                    code,body,_=call('backups')
                    if code==200 and body['recovery']['state']=='error':self.fail(body['recovery'])
                    time.sleep(.04)
                else:self.fail('activation timed out')
                self.assertEqual(active_data(data),target/'data')
                self.assertEqual((root/'doc.txt').read_text(),'after');self.assertEqual((target/'Documents'/'doc.txt').read_text(),'before')
                safety=Path(ptr['safety']);self.assertGreater(verify(safety,password=backup_pw if network and available() else None),0)
                self.assertEqual(safety.suffix,'.lgbak' if network and available() else '.zip')
                self.assertEqual(call('mkdir',{'parent':'','name':'stale'})[0],401 if network else 403)
                cookie='';csrf='';self.assertEqual(login()['root'],str(target/'Documents'))
                self.assertEqual(call('backups')[1]['activation_info']['safety'],str(safety))
                self.assertEqual(call('mkdir',{'parent':'','name':'new-folder'})[0],201)
                self.assertTrue((target/'Documents'/'new-folder').is_dir());self.assertFalse((root/'new-folder').exists())
                self.assertFalse(call('backups')[1]['config']['enabled'])
                with self.assertRaises(RuntimeError):
                    with ProfileLock(target/'data'):pass
                if network:
                    self.assertEqual(load_profile(target/'data')['setup'],settings)
                    self.assertEqual(call('login',{'username':'admin','password':oldpw},auth=False)[0],401)
                stop();start();self.assertEqual(login()['root'],str(target/'Documents'));stop()
                # Offline assistant backs up the active profile through the anchor.
                extra=base/'active.zip';backup_active(data,target/'Documents',extra);self.assertGreater(verify(extra),0)
                self.assertEqual(rollback_offline(data),data);self.assertEqual(active_data(data),data)
                start();self.assertEqual(login()['root'],str(root));self.assertTrue((target/'Documents'/'new-folder').exists());stop()
            finally:stop()
    def test_http_activation_and_restart(self):self.exercise()
    @unittest.skipUnless(shutil.which('openssl') and available(),'OpenSSL and cryptography required')
    def test_https_activation_keeps_current_security_and_encrypts_safety(self):self.exercise(True)
