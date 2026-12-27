"""Exercise administrator password rotation over a real trusted test TLS connection."""
import http.client
import json
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from server import Application, Server
from setup_profile import AdminCredential, tls_context
from runtime_profile import save_profile, load_profile
from diagnostic_reseau import diagnostic

@unittest.skipUnless(shutil.which('openssl'), 'OpenSSL requis')
class NetworkProfileHTTPTests(unittest.TestCase):
    def test_password_change_and_session_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); docs=base/'docs';docs.mkdir();data=base/'data';data.mkdir()
            cert=base/'cert.pem';key=base/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            old='OldPassword-test123';new='NewPassword-test123'
            settings={'mode':'network','hostname':'ged.example.test','https_cert':str(cert),'https_key':str(key),'port':8765,'admin':AdminCredential.create(old)}
            save_profile(data,docs,settings)
            app=Application(docs,data,AdminCredential(settings['admin']));app.secure=True;app.managed_admin=True;app.allowed_host=settings['hostname']
            server=Server(('127.0.0.1',0),app);server.socket=tls_context(str(cert),str(key)).wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            port=server.server_address[1];ctx=ssl.create_default_context(cafile=str(cert))
            def call(path,payload=None,cookie=None,csrf=None,host='localhost'):
                c=http.client.HTTPSConnection('localhost',port,context=ctx,timeout=10)
                headers={'Host':f'{host}:{port}'}
                if payload is not None:headers.update({'Content-Type':'application/json','Origin':f'https://{host}:{port}'})
                if cookie:headers['Cookie']=cookie
                if csrf:headers['X-LibreGED-CSRF']=csrf
                try:
                    c.request('GET' if payload is None else 'POST','/api/'+path,body=None if payload is None else json.dumps(payload),headers=headers)
                    r=c.getresponse();return r.status,json.loads(r.read()),r.getheader('Set-Cookie')
                finally:c.close()
            try:
                self.assertEqual(diagnostic(f'https://localhost:{port}',str(cert))['app'],'LibreGED NG')
                with self.assertRaises(ssl.SSLCertVerificationError):diagnostic(f'https://localhost:{port}')
                self.assertEqual(call('native/health',host='evil.example.test')[0],403)
                self.assertEqual(call('native/health',host='ged.example.test')[0],200)
                code,body,cookie=call('login',{'password':old});self.assertEqual(code,200);csrf=body['csrf'];self.assertIn('Secure',cookie);cookie=cookie.split(';')[0]
                _,_,second=call('login',{'password':old});second=second.split(';')[0]
                self.assertFalse(call('profile',cookie=cookie)[1]['admin_password_external'])
                change={'action':'password','old_password':old,'new_password':new}
                self.assertEqual(call('profile',change,cookie)[0],403)
                self.assertEqual(call('profile',dict(change,old_password='wrong'),cookie,csrf)[0],403)
                self.assertEqual(call('profile',dict(change,new_password='short'),cookie,csrf)[0],400)
                self.assertEqual(call('profile',change,cookie,csrf)[0],200)
                self.assertEqual(call('bootstrap',cookie=cookie)[0],401)
                self.assertEqual(call('bootstrap',cookie=second)[0],401)
                self.assertEqual(call('login',{'password':old})[0],401)
                self.assertEqual(call('login',{'password':new})[0],200)
                self.assertTrue(AdminCredential(load_profile(data)['setup']['admin']).verify(new))
            finally:server.shutdown();server.server_close();thread.join()
