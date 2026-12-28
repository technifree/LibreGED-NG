"""Confiance privée limitée à une origine, sans modification du système."""
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from companion import companion as c
from server import Application, Server
from setup_profile import AdminCredential, tls_context


class CompanionPreferencesTests(unittest.TestCase):
    def test_only_direct_numeric_local_launch_skips_consent(self):
        self.assertTrue(c._integrated_origin('http://127.0.0.1:8765', True))
        for origin, integrated in [('http://127.0.0.1:8765',False), ('http://localhost:8765',True), ('https://127.0.0.1:8765',True), ('https://192.168.1.1:8765',True)]:
            self.assertFalse(c._integrated_origin(origin, integrated))

    def test_language_preference_and_integrated_override(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, '_config_root', return_value=Path(tmp)), patch.dict(c.os.environ, {'LIBREGED_COMPANION_LANG': ''}):
            c._atomic_private_json(c._language_file(), {'language':'en'})
            self.assertEqual(c._load_language(), 'en')
            with patch.dict(c.os.environ, {'LIBREGED_COMPANION_LANG':'fr'}):
                self.assertEqual(c._load_language(), 'fr')
            with patch.object(c, 'LANG','en'):
                self.assertIn('unreachable',str(c._connection_error(ConnectionRefusedError())))
                self.assertIn('not trusted',str(c._connection_error(ssl.SSLCertVerificationError())))

    def test_forget_consent_and_no_effect_on_other_origin(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, '_config_root',return_value=Path(tmp)):
            one='https://ged.example.test:8765'; two='https://ged.example.test:8766'
            c.trust_origin(one); c.trust_origin(two)
            c._atomic_private_json(c._ca_record(one), {'origin':one,'pem':'fake'})
            self.assertIn(one,c.configured_origins())
            c.forget_origin(one)
            self.assertEqual(c.trusted_origins(),{two})
            self.assertFalse(c._ca_record(one).exists())


@unittest.skipUnless(shutil.which('openssl'), 'OpenSSL requis')
class PrivateCertificateTests(unittest.TestCase):
    def test_verified_ca_with_real_https_download_and_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); docs=base/'docs'; docs.mkdir(); doc=docs/'a.txt'; doc.write_text('Version A')
            cert=base/'cert.pem'; key=base/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-addext','basicConstraints=critical,CA:TRUE','-keyout',str(key),'-out',str(cert)], check=True, stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            fingerprint=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
            password='Temporary-test-password-123'
            app=Application(docs,base/'data',AdminCredential(AdminCredential.create(password)))
            app.secure=True
            server=Server(('127.0.0.1',0),app)
            server.socket=tls_context(str(cert),str(key)).wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            port=server.server_address[1]; origin=f'https://127.0.0.1:{port}'; wrong_name=f'https://localhost:{port}'
            try:
                with patch.object(c,'_config_root',return_value=base/'client'):
                    with self.assertRaises(c.CertificateTrustError):c.check_server(origin)
                    with self.assertRaises(c.CompanionError):c.configure_ca(origin,cert,'00'*32)
                    with self.assertRaises(c.CompanionError):c.configure_ca(origin,key,fingerprint)
                    with self.assertRaises(c.CertificateTrustError):c.configure_ca(wrong_name,cert,fingerprint)
                    self.assertFalse(c._ca_record(origin).exists())
                    self.assertFalse(c._ca_record(wrong_name).exists())
                    c.configure_ca(origin,cert,':'.join(fingerprint[i:i+2] for i in range(0,64,2)))
                    self.assertEqual(c.check_server(origin)['version'],'0.8.0-alpha2')
                    self.assertTrue(c._tls_context(origin).check_hostname)
                    self.assertEqual(c._tls_context(origin).verify_mode,ssl.CERT_REQUIRED)
                    self.assertNotIn(origin,c.trusted_origins()) # TLS trust is not application consent.
                    with self.assertRaises(c.CertificateTrustError):c.check_server(wrong_name)
                    conn=http.client.HTTPSConnection('127.0.0.1',port,context=ssl.create_default_context(cafile=str(cert)),timeout=8)
                    try:
                        conn.request('POST','/api/login',json.dumps({'username':'admin','password':password}),headers={'Content-Type':'application/json','Origin':origin})
                        resp=conn.getresponse(); self.assertEqual(resp.status,200); cookie=resp.getheader('Set-Cookie').split(';')[0]; csrf=json.loads(resp.read())['csrf']
                        conn.request('POST','/api/native/ticket',json.dumps({'path':'a.txt','mode':'edit'}),headers={'Content-Type':'application/json','Origin':origin,'Cookie':cookie,'X-LibreGED-CSRF':csrf})
                        resp=conn.getresponse(); self.assertEqual(resp.status,200); uri=json.loads(resp.read())['uri']
                    finally:conn.close()
                    actual_origin,ticket=c.parse_protocol_uri(uri); self.assertEqual(actual_origin,origin)
                    claim=c._json_request(origin,'/api/native/claim',{'ticket':ticket})
                    local=base/'copy.txt'; c._download_document(origin,claim,local); self.assertEqual(local.read_text(),'Version A')
                    local.write_text('Version B'); result=c._commit_file(origin,claim['write_token'],local)
                    self.assertTrue(result['changed']);self.assertEqual(doc.read_text(),'Version B')
                    c.forget_origin(origin)
                    with self.assertRaises(c.CertificateTrustError):c.check_server(origin)
            finally:server.shutdown();server.server_close();thread.join()

    def test_refused_connection_is_not_a_certificate_error(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        with self.assertRaises(c.CompanionError) as ctx:c.check_server(f'https://127.0.0.1:{port}')
        self.assertNotIsInstance(ctx.exception,c.CertificateTrustError)
