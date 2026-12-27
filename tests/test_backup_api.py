import http.client,json,tempfile,threading,unittest,shutil,ssl,subprocess
from pathlib import Path
from server import Application,Server
from runtime_profile import ProfileLock,save_profile
from sauvegarde import verify
from backup_crypto import available,is_encrypted
from setup_profile import tls_context

class BackupAPITest(unittest.TestCase):
    def test_admin_only_and_online_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'docs';data=base/'data';dest=base/'out'
            with ProfileLock(data):
                app=Application(root,data,'Admin-test123');save_profile(data,root)
                (root/'doc.txt').write_text('Test');app.store.index_file('doc.txt')
                server=Server(('127.0.0.1',0),app);port=server.server_address[1];thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                def call(path,payload=None,credentials=None,csrf=True):
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=10);headers={}
                    if payload is not None:headers.update({'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
                    if credentials:
                        token,key=credentials;headers['Cookie']='libreged_sid='+token
                        if csrf:headers['X-LibreGED-CSRF']=key
                    try:
                        c.request('GET' if payload is None else 'POST','/api/'+path,body=None if payload is None else json.dumps(payload),headers=headers)
                        r=c.getresponse();return r.status,json.loads(r.read())
                    finally:c.close()
                try:
                    admin=app.create_session();self.assertEqual(call('backups')[0],401)
                    cfg={'action':'configure','directory':str(dest),'enabled':False,'frequency':'daily','hour':'22:00','retention':2}
                    self.assertEqual(call('backups',cfg,admin,False)[0],403)
                    self.assertEqual(call('users',{'action':'create','username':'reader','password':'Reader-test123','role':'reader','display_name':'Reader'},admin)[0],201)
                    reader=app.create_session('reader');self.assertEqual(call('backups',credentials=reader)[0],403);self.assertEqual(call('backups',cfg,reader)[0],403)
                    self.assertEqual(call('backups',cfg,admin)[0],200)
                    self.assertEqual(call('backups',dict(cfg,encrypted=True,password='NotSentViaHTTP123'),admin)[0],403)
                    self.assertFalse(app.backups.snapshot()['config']['encrypted'])
                    self.assertEqual(call('backups',{'action':'unlock','password':'secret','start':True},admin)[0],403)
                    with app.backup_gate.snapshot():
                        self.assertEqual(call('mkdir',{'parent':'','name':'blocked'},admin)[0],503)
                        self.assertEqual(call('list',credentials=admin)[0],200)
                        self.assertEqual(call('logout',{},reader)[0],200)
                    self.assertEqual(call('backups',{'action':'start'},admin)[0],200)
                    app.backups.worker.join(10);self.assertFalse(app.backups.worker.is_alive())
                    code,body=call('backups',credentials=admin);self.assertEqual(code,200);self.assertEqual(body['status']['state'],'success',body)
                    self.assertGreater(verify(body['history'][0]['path']),0)
                    self.assertEqual(call('mkdir',{'parent':'','name':'after'},admin)[0],201)
                    archive=body['history'][0]['path'];target=base/'recovered'
                    req={'action':'restore','archive':archive,'destination':str(target)}
                    self.assertEqual(call('backups',req,app.create_session('reader'))[0],403)
                    self.assertEqual(call('backups',req,admin,False)[0],403)
                    self.assertEqual(call('backups',dict(req,destination=str(root/'nested')),admin)[0],400)
                    self.assertEqual(call('backups',dict(req,destination=str(data)),admin)[0],400)
                    self.assertEqual(call('backups',dict(req,action='verify'),admin)[0],200)
                    app.backups.worker.join(10)
                    self.assertEqual(call('backups',credentials=admin)[1]['recovery']['message'],'verified')
                    self.assertEqual(call('backups',req,admin)[0],200)
                    app.backups.worker.join(10)
                    self.assertEqual(call('backups',credentials=admin)[1]['recovery']['state'],'success')
                    self.assertEqual((target/'Documents'/'doc.txt').read_text(),'Test')
                    self.assertTrue((root/'after').is_dir())
                    self.assertEqual(call('backups',req,admin)[0],409)

                finally:server.shutdown();server.server_close();app.backups.close();thread.join()

    @unittest.skipUnless(shutil.which('openssl') and available(), 'OpenSSL and cryptography required')
    def test_encrypted_backup_via_real_https(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'docs';data=base/'data';dest=base/'out'
            cert=base/'cert.pem';key=base/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with ProfileLock(data):
                app=Application(root,data,'Admin-test123');app.secure=True;save_profile(data,root)
                (root/'secret.txt').write_text('private content');app.store.index_file('secret.txt')
                server=Server(('127.0.0.1',0),app);server.socket=tls_context(str(cert),str(key)).wrap_socket(server.socket,server_side=True)
                port=server.server_address[1];thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                token,csrf=app.create_session();ctx=ssl.create_default_context(cafile=str(cert));origin=f'https://localhost:{port}'
                def call(payload=None,authorized=True,with_csrf=True):
                    c=http.client.HTTPSConnection('localhost',port,context=ctx,timeout=10);headers={}
                    if authorized:headers['Cookie']='libreged_sid='+token
                    if payload is not None:
                        headers.update({'Content-Type':'application/json','Origin':origin})
                        if with_csrf:headers['X-LibreGED-CSRF']=csrf
                    try:
                        c.request('GET' if payload is None else 'POST','/api/backups',body=None if payload is None else json.dumps(payload),headers=headers)
                        r=c.getresponse();return r.status,json.loads(r.read())
                    finally:c.close()
                try:
                    password='Test-backup-HTTPS-2026'
                    cfg={'action':'configure','directory':str(dest),'enabled':False,'frequency':'daily','hour':'22:00','retention':2,'encrypted':True,'password':password}
                    self.assertEqual(call(cfg,authorized=False)[0],401)
                    self.assertEqual(call(cfg,with_csrf=False)[0],403)
                    status,body=call(cfg);self.assertEqual(status,200,body);self.assertTrue(body['unlocked']);self.assertNotIn(password,json.dumps(body));self.assertNotIn('password_verifier',body['config'])
                    # Simulate the in-memory secret being lost on server restart.
                    app.backups._password=None;app.backups.status['state']='locked'
                    before=(data/'backup-settings.json').read_bytes()
                    unlock={'action':'unlock','password':password,'start':True}
                    self.assertEqual(call(unlock,authorized=False)[0],401)
                    self.assertEqual(call(unlock,with_csrf=False)[0],403)
                    self.assertEqual(call(dict(unlock,password='wrong-password'))[0],400)
                    self.assertFalse(call()[1]['unlocked'])
                    self.assertEqual((data/'backup-settings.json').read_bytes(),before)
                    self.assertEqual(call(dict(unlock,start=False))[0],200)
                    self.assertTrue(call()[1]['unlocked']);self.assertEqual(call()[1]['history'],[])
                    self.assertEqual((data/'backup-settings.json').read_bytes(),before)
                    app.backups._password=None;app.backups.status['state']='locked'
                    self.assertEqual(call(unlock)[0],200)
                    app.backups.worker.join(20);self.assertFalse(app.backups.worker.is_alive())
                    status,body=call();self.assertEqual(status,200);self.assertEqual(body['status']['state'],'success',body)
                    a=Path(body['history'][0]['path']);self.assertTrue(is_encrypted(a));self.assertGreater(verify(a,password),0)
                    self.assertNotIn(password,(data/'backup-settings.json').read_text())
                    req={'action':'restore','archive':str(a),'destination':str(base/'restored'),'password':'wrong-password'}
                    self.assertEqual(call(req)[0],200);app.backups.worker.join(20)
                    self.assertEqual(call()[1]['recovery']['state'],'error');self.assertFalse((base/'restored').exists())
                    self.assertEqual(call(dict(req,password=password))[0],200);app.backups.worker.join(20)
                    self.assertEqual(call()[1]['recovery']['state'],'success')
                    self.assertEqual((base/'restored'/'Documents'/'secret.txt').read_text(),'private content')
                    self.assertNotIn(password,json.dumps(call()[1]))
                    def upload(blob, authorized=True, with_csrf=True, name='backup.lgbak'):
                        c=http.client.HTTPSConnection('localhost',port,context=ctx,timeout=10)
                        headers={'Content-Type':'application/octet-stream','Origin':origin}
                        if authorized:headers['Cookie']='libreged_sid='+token
                        if with_csrf:headers['X-LibreGED-CSRF']=csrf
                        try:
                            c.request('POST','/api/backups/import?name='+name,body=blob,headers=headers)
                            r=c.getresponse();return r.status,json.loads(r.read())
                        finally:c.close()
                    self.assertEqual(upload(a.read_bytes(),authorized=False)[0],401)
                    self.assertEqual(upload(a.read_bytes(),with_csrf=False)[0],403)
                    self.assertEqual(upload(b'bad',name='bad.txt')[0],400)
                    code,staged=upload(a.read_bytes());self.assertEqual(code,201,staged)
                    staged_path=Path(staged['archive']);self.assertTrue(staged_path.is_relative_to(data));self.assertEqual(staged_path.read_bytes(),a.read_bytes())
                    self.assertEqual(call(dict(req,archive=str(staged_path),destination=str(base/'from-import'),password=password))[0],200)
                    app.backups.worker.join(20);self.assertEqual(call()[1]['recovery']['state'],'success')
                    self.assertEqual((base/'from-import'/'Documents'/'secret.txt').read_text(),'private content')
                    code,second=upload(a.read_bytes());self.assertEqual(code,201);self.assertFalse(staged_path.exists());self.assertTrue(Path(second['archive']).exists())
                    app.backups.close();self.assertFalse(Path(second['archive']).exists())


                finally:server.shutdown();server.server_close();app.backups.close();thread.join()
