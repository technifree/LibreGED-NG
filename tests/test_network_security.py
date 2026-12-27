import unittest
import tempfile
from pathlib import Path
from network_security import host_allowed, LoginThrottle
from runtime_profile import save_profile, load_profile, write_profile
from setup_profile import AdminCredential

class SecurityTests(unittest.TestCase):
    def test_explicit_dns_and_local(self):
        self.assertTrue(host_allowed(['ged.example.test:8765'], True, 'ged.example.test'))
        self.assertFalse(host_allowed(['evil.example.test:8765'], True, 'ged.example.test'))
        self.assertFalse(host_allowed(['ged.example.test:8765'], False, 'ged.example.test'))
        self.assertTrue(host_allowed(['127.0.0.1:8765'], False))
        self.assertTrue(host_allowed(['192.168.1.35:8765'], True))
        self.assertTrue(host_allowed(['[::1]:8765'], False))
    def test_malformed_hosts(self):
        for values in ([], ['localhost','localhost'], ['localhost:bad'], ['localhost:'], ['localhost:0'], ['localhost:8765/'], ['localhost@evil.test'], ['[::1]junk'], ['localhost,evil.test']):
            self.assertFalse(host_allowed(values, True), values)
    def test_throttle_per_source(self):
        now=[100.0]; throttle=LoginThrottle(lambda:now[0])
        for i in range(8):
            self.assertFalse(throttle.blocked('a','reader'));throttle.failure('a','reader')
        self.assertTrue(throttle.blocked('a','reader'))
        self.assertFalse(throttle.blocked('b','reader'))
        now[0]+=301
        self.assertFalse(throttle.blocked('a','reader'))
    def test_throttle_admin_across_sources(self):
        now=[100.0]; throttle=LoginThrottle(lambda:now[0])
        for i in range(12):
            self.assertFalse(throttle.blocked(str(i),'admin'));throttle.failure(str(i),'admin')
        self.assertTrue(throttle.blocked('new','admin'))
        self.assertFalse(throttle.blocked('new','reader'))
        now[0]+=301
        self.assertFalse(throttle.blocked('new','admin'))
    def test_atomic_credential_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);root=data/'docs'
            settings={'mode':'network','hostname':'ged.example.test','https_cert':str(data/'cert.pem'),'https_key':str(data/'key.pem'),'port':8765,'admin':AdminCredential.create('old-password-123')}
            save_profile(data,root,settings)
            value=load_profile(data);value['setup']['admin']=AdminCredential.create('new-password-123');write_profile(data,value)
            actual=load_profile(data)
            self.assertEqual(actual['root'],str(root))
            self.assertTrue(AdminCredential(actual['setup']['admin']).verify('new-password-123'))
            self.assertFalse(AdminCredential(actual['setup']['admin']).verify('old-password-123'))

    def test_offline_reset_preserves_profile(self):
        from unittest.mock import patch
        from server import main
        from runtime_profile import ProfileLock
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);root=data/'docs'
            settings={'mode':'network','hostname':'ged.example.test','https_cert':str(data/'cert.pem'),'https_key':str(data/'key.pem'),'port':8765,'admin':AdminCredential.create('old-password-123')}
            save_profile(data,root,settings)
            argv=['server.py','--installed','--data',str(data),'--reset-admin-password']
            with patch('sys.argv',argv),patch('getpass.getpass',side_effect=['different-password123','different-password123']):
                main()
            self.assertTrue(AdminCredential(load_profile(data)['setup']['admin']).verify('different-password123'))
            self.assertEqual(load_profile(data)['root'],str(root))
            with ProfileLock(data),patch('sys.argv',argv),patch('getpass.getpass') as prompt:
                with self.assertRaises(SystemExit):main()
                prompt.assert_not_called()
