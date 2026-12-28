import unittest, tempfile, subprocess, shutil, plistlib
from pathlib import Path
from server_setup_cli import verify_certificate, provision
from server_service import launchd_unit
from server import WEB

class SetupTests(unittest.TestCase):
    def test_launchd(self):
        p=plistlib.loads(launchd_unit('/tmp/data','libreged','/opt/app').encode())
        self.assertEqual(p['UserName'],'libreged')
        self.assertIn('--server-service',p['ProgramArguments'])
        with self.assertRaises(ValueError): launchd_unit('/tmp/data','root','/opt/app')
    @unittest.skipUnless(shutil.which('openssl'),'openssl required')
    def test_cert_and_profile(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t); cert=b/'cert.pem'; key=b/'key.pem'; docs=b/'docs'; docs.mkdir()
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=ged.example.test','-addext','subjectAltName=DNS:ged.example.test','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True)
            verify_certificate(cert,key,'ged.example.test')
            with self.assertRaises(ValueError): verify_certificate(cert,key,'other.example.test')
            payload=dict(root=str(docs),hostname='ged.example.test',cert=str(cert),key=str(key),password='test-password-123',confirmation='test-password-123')
            provision(b/'data',WEB,payload,8772)
            with self.assertRaises(ValueError): provision(b/'data',WEB,payload,8772)
