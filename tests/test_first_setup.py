import json
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from runtime_profile import ProfileLock, load_profile, save_profile, installed_root
from setup_profile import AdminCredential, prepare_setup, validate_settings
from setup_wizard import SetupServer

WEB=Path(__file__).resolve().parents[1]/'web'

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=Path(self.temp.name)
        self.data=self.base/'profile'; self.data.mkdir()
        self.docs=self.base/'docs'; self.docs.mkdir()
        (self.docs/'original.txt').write_text('Original',encoding='utf-8')
        self.server=SetupServer(self.data,WEB,8765)
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.02},daemon=True); self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,path,payload=None,auth=True,origin=None,host=None):
        headers={}
        if auth:headers['X-LibreGED-Setup']=self.server.token
        if host:headers['Host']=host
        if payload is not None:
            headers.update({'Content-Type':'application/json','Origin':origin or self.server.origin})
        req=urllib.request.Request(self.server.origin+path, data=None if payload is None else json.dumps(payload).encode(),headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=10) as result:
                return result.status,result.read()
        except urllib.error.HTTPError as error:return error.code,error.read()
    def test_assets_and_private_api(self):
        self.assertEqual(self.server.server_address[0],'127.0.0.1')
        self.assertEqual(self.request('/',auth=False)[0],200)
        self.assertEqual(self.request('/api/info',auth=False)[0],403)
        self.assertEqual(self.request('/api/info',host='evil.example')[0],403)
        self.assertEqual(self.request('/api/info')[0],200)
        self.assertEqual(self.request('/setup.js')[0],200)
        self.assertEqual(self.request('/server.py')[0],404)
    def test_heartbeat_renews_idle_deadline(self):
        self.server.last_activity=time.monotonic()-1801
        self.assertTrue(self.server.idle_expired())
        self.assertEqual(self.request('/api/heartbeat',auth=False)[0],403)
        self.assertTrue(self.server.idle_expired())
        self.assertEqual(self.request('/api/heartbeat')[0],200)
        self.assertFalse(self.server.idle_expired())
    def test_startup_status_requires_ticket(self):
        self.assertEqual(self.request('/api/finish',{'mode':'local','root':str(self.docs),'create':False})[0],200)
        self.assertEqual(self.request('/api/status',auth=False)[0],403)
        self.assertEqual(json.loads(self.request('/api/status')[1]),{'state':'starting'})
        self.server.startup={'state':'ready','url':'http://127.0.0.1:8765/'}
        self.assertEqual(json.loads(self.request('/api/status')[1])['state'],'ready')
    def test_browse_and_validation(self):
        code,body=self.request('/api/browse',{'path':str(self.base)})
        self.assertEqual(code,200);self.assertIn('docs',json.loads(body)['dirs'])
        self.assertEqual(self.request('/api/browse',{'path':str(self.base)},origin='http://evil.example')[0],403)
        self.assertEqual(self.request('/api/check-library',{'root':str(self.base),'create':False})[0],400)
        self.assertEqual(self.request('/api/check-library',{'root':str(self.data/'nested'),'create':True})[0],400)
        self.assertEqual(self.request('/api/check-library',{'root':str(self.base/'missing'),'create':False})[0],400)
        self.assertFalse((self.base/'missing').exists())
    def test_finish_local_preserves_documents(self):
        payload={'mode':'local','root':str(self.docs),'create':False}
        self.assertEqual(self.request('/api/finish',payload,auth=False)[0],403)
        self.assertEqual(self.request('/api/finish',payload)[0],200)
        self.assertTrue(self.server.done.wait(1));root,settings=self.server.result
        self.assertEqual(root,self.docs);self.assertEqual(settings,{'mode':'local'})
        self.assertEqual((self.docs/'original.txt').read_text(),'Original')
        self.assertEqual(list(self.docs.iterdir()),[self.docs/'original.txt'])
        with ProfileLock(self.data):save_profile(self.data,root,settings)
        self.assertEqual(load_profile(self.data)['setup'],settings)
        self.assertEqual(installed_root(self.data),self.docs)
        self.assertEqual(self.request('/api/finish',payload)[0],409)
    def test_cancel_does_not_save_profile(self):
        self.assertEqual(self.request('/api/cancel',{})[0],200)
        self.assertTrue(self.server.done.wait(1));self.assertIsNone(self.server.result)
        self.assertIsNone(load_profile(self.data))
    def test_invalid_network_does_not_create_library(self):
        root=self.base/'new'
        self.assertEqual(self.request('/api/finish',{'mode':'network','root':str(root),'create':True,'hostname':'https://example.net'})[0],400)
        self.assertFalse(root.exists());self.assertFalse(self.server.done.is_set())
    def test_credential_hash(self):
        password='Mon mot de passe éèà 123'
        value=AdminCredential.create(password)
        self.assertNotIn(password,json.dumps(value))
        self.assertTrue(AdminCredential(value).verify(password));self.assertFalse(AdminCredential(value).verify('wrong'))
        with self.assertRaises(ValueError):AdminCredential.create('short')
        with self.assertRaises(ValueError):AdminCredential({'salt':'invalid','digest':'0'*64,'iterations':480000})
    @unittest.skipUnless(shutil.which('openssl'),'openssl requis pour le certificat de test')
    def test_network_setup(self):
        cert=self.base/'cert.pem';key=self.base/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=ged.example.test','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        password='Exemple uniquement 123'
        payload={'mode':'network','root':str(self.docs),'create':False,'hostname':'ged.example.test','cert':str(cert),'key':str(key),'password':password,'confirmation':password}
        self.assertEqual(self.request('/api/finish',payload)[0],200)
        self.assertTrue(self.server.done.wait(1));root,settings=self.server.result
        self.assertEqual(settings['mode'],'network');self.assertEqual(settings['port'],8765)
        self.assertTrue(AdminCredential(settings['admin']).verify(password))
        with ProfileLock(self.data):save_profile(self.data,root,settings)
        self.assertNotIn(password,(self.data/'profile.json').read_text())
        self.assertEqual(load_profile(self.data)['setup'],settings)

if __name__=='__main__':unittest.main()
