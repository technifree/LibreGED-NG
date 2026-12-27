import json
import logging
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from backup_crypto import (available, encrypt_file, decrypt_file, is_encrypted,
                           CHUNK, HEADER, TAG, make_verifier, check_password)
from backup_service import BackupService, WriteBarrier
from runtime_profile import save_profile, load_profile
from sauvegarde import backup, verify, restore
from storage import Store

PASSWORD='Test-local-2026-été-XYZ'
OTHER='Wrong-password-2026-XYZ'


@unittest.skipUnless(available(), 'Python cryptography required for encrypted backup tests')
class EncryptionTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.base=Path(work.name)
        self.root=self.base/'docs';self.data=self.base/'data';self.dest=self.base/'backups'
        self.log=logging.getLogger('backup-crypto-test');self.store=Store(self.root,self.data,self.log)
        self.file=self.root/'Facture privée.txt';self.file.write_bytes(b'confidential-content-unique')
        self.store.index_file(self.file.name);self.store.set_metadata(self.file.name,{'tags':'Privé','comment':'Commentaire'})
        save_profile(self.data,self.root,{'mode':'local'})
        self.app=SimpleNamespace(data=self.data,store=self.store,backup_gate=WriteBarrier(),log=self.log)
        self.cfg=dict(directory=str(self.dest),enabled=False,frequency='daily',hour='22:00',retention=1)

    def service(self):
        s=BackupService(self.app);self.addCleanup(s.close);return s

    def encrypted_archive(self):
        out=self.base/'secure.lgbak';backup(self.root,self.data,out,password=PASSWORD);return out

    def run_job(self,s,automatic=False):
        s.start(automatic);s.worker.join(20);self.assertFalse(s.worker.is_alive());self.assertEqual(s.status['state'],'success',s.status)
        return Path(s.snapshot()['history'][0]['path'])

    def test_roundtrip_metadata_and_no_visible_names(self):
        a=self.encrypted_archive();self.assertTrue(is_encrypted(a));self.assertNotIn(self.file.name.encode(),a.read_bytes());self.assertNotIn(b'confidential-content-unique',a.read_bytes())
        self.assertGreater(verify(a,PASSWORD),2)
        root=self.base/'restored';data=self.base/'restored-data';restore(a,root,data,password=PASSWORD)
        self.assertEqual((root/self.file.name).read_bytes(),self.file.read_bytes())
        self.assertEqual(Store(root,data,self.log).metadata(self.file.name)['tags'],'Privé')
        self.assertEqual(load_profile(data)['root'],str(root))

    def test_wrong_password_missing_password_and_no_partial_restore(self):
        a=self.encrypted_archive()
        for pw in (None,OTHER):
            with self.assertRaises(ValueError):verify(a,pw)
            with self.assertRaises(ValueError):restore(a,self.base/'restored',self.base/'data2',password=pw)
            self.assertFalse((self.base/'restored').exists());self.assertFalse((self.base/'data2').exists())

    def test_envelope_multiblock_tampering_and_randomization(self):
        src=self.base/'raw';src.write_bytes(os.urandom(CHUNK*2+71));a=self.base/'a.lgbak';b=self.base/'b.lgbak';out=self.base/'decoded'
        encrypt_file(src,a,PASSWORD);encrypt_file(src,b,PASSWORD)
        self.assertNotEqual(a.read_bytes(),b.read_bytes())
        decrypt_file(a,out,PASSWORD);self.assertEqual(out.read_bytes(),src.read_bytes());out.unlink()
        raw=a.read_bytes();unit=CHUNK+TAG
        swapped=raw[:HEADER.size]+raw[HEADER.size+unit:HEADER.size+2*unit]+raw[HEADER.size:HEADER.size+unit]+raw[HEADER.size+2*unit:]
        damaged=bytearray(raw);damaged[-1]^=1
        header=bytearray(raw);header[9]^=1
        bad=self.base/'bad.lgbak'
        for corrupt in (swapped,bytes(damaged),bytes(header),raw[:-1],raw+b'x'):
            bad.write_bytes(corrupt)
            with self.assertRaises(ValueError):decrypt_file(bad,out,PASSWORD)
            self.assertFalse(out.exists())

    def test_empty_envelope_and_no_overwrite(self):
        src=self.base/'raw';src.write_bytes(b'');a=self.base/'empty.lgbak';out=self.base/'decoded'
        encrypt_file(src,a,PASSWORD);decrypt_file(a,out,PASSWORD);self.assertEqual(out.read_bytes(),b'')
        before=a.read_bytes()
        with self.assertRaises(FileExistsError):encrypt_file(src,a,PASSWORD)
        self.assertEqual(before,a.read_bytes())
        with self.assertRaises(FileExistsError):decrypt_file(a,out,PASSWORD)
        self.assertEqual(out.read_bytes(),b'')

    def test_plain_zip_compatibility_and_disguised_plain_refused(self):
        a=self.base/'legacy.zip';backup(self.root,self.data,a);self.assertGreater(verify(a),0)
        with self.assertRaises(ValueError):verify(a,PASSWORD)
        b=self.base/'disguised.lgbak';b.write_bytes(a.read_bytes())
        with self.assertRaises(ValueError):verify(b)
        with self.assertRaises(ValueError):backup(self.root,self.data,self.base/'plain.lgbak')
        root=self.base/'restored';data=self.base/'new-data';restore(a,root,data);self.assertTrue((root/self.file.name).exists())

    def test_password_verifier_and_persisted_settings_no_secret(self):
        v=make_verifier(PASSWORD);self.assertTrue(check_password(PASSWORD,v));self.assertFalse(check_password(OTHER,v));self.assertNotEqual(v,make_verifier(PASSWORD))
        s=self.service();s.configure(dict(self.cfg,encrypted=True,password=PASSWORD))
        raw=s.path.read_text();self.assertNotIn(PASSWORD,raw);self.assertNotIn('password_verifier',s.snapshot()['config']);self.assertNotIn(PASSWORD,json.dumps(s.snapshot()));self.assertTrue(s.snapshot()['unlocked'])
        s.configure(dict(self.cfg,encrypted=True,password=''));self.assertTrue(s.snapshot()['unlocked'])
        s.close();self.assertFalse(s.snapshot()['unlocked'])

    def test_schedule_locked_after_restart_and_catchup_after_unlock(self):
        s=self.service();s.configure(dict(self.cfg,enabled=True,encrypted=True,password=PASSWORD));s.config['last_slot']='2026-12-20T22:00';s.save();s.close()
        s=self.service();due=datetime(2026,12,24,10);self.assertFalse(s.snapshot()['unlocked']);before=s.config['last_slot']
        s.tick(due);self.assertEqual(s.status['state'],'locked');self.assertEqual(s.config['last_slot'],before);self.assertEqual(list(self.dest.glob('*')),[])
        with self.assertRaises(ValueError):s.start()
        with self.assertRaises(ValueError):s.configure(dict(self.cfg,enabled=True,encrypted=True,password=OTHER))
        self.assertFalse(s.snapshot()['unlocked'])
        s.configure(dict(self.cfg,enabled=True,encrypted=True,password=PASSWORD));s.tick(due);s.worker.join(20)
        self.assertEqual(s.status['state'],'success',s.status);self.assertEqual(s.config['last_slot'],'2026-12-23T22:00');a=Path(s.snapshot()['history'][0]['path']);self.assertTrue(is_encrypted(a));self.assertGreater(verify(a,PASSWORD),0)
        self.assertFalse(list(self.dest.glob('*.zip')))

    def test_encrypted_rotation_preserves_manual_plain_and_old_password(self):
        s=self.service();s.configure(self.cfg);plain=self.run_job(s,True)
        s.configure(dict(self.cfg,encrypted=True,password=PASSWORD));manual=self.run_job(s);old=self.run_job(s,True);recent=self.run_job(s,True)
        self.assertFalse(old.exists());self.assertTrue(manual.exists());self.assertTrue(plain.exists());self.assertTrue(recent.exists())
        s.configure(dict(self.cfg,encrypted=True,password=OTHER,change_password=True));latest=self.run_job(s,True)
        self.assertTrue(recent.exists(),'archive with old password must not be deleted');self.assertGreater(verify(latest,OTHER),0);self.assertGreater(verify(recent,PASSWORD),0)

    def test_restored_settings_are_inert_and_history_not_rotated(self):
        s=self.service();s.configure(dict(self.cfg,enabled=True,encrypted=True,password=PASSWORD,frequency='weekly',retention=2));first=self.run_job(s,True);a=self.run_job(s,True)
        root=self.base/'restored';data=self.base/'new-data';restore(a,root,data,password=PASSWORD)
        cfg=json.loads((data/'backup-settings.json').read_text());self.assertFalse(cfg['enabled']);self.assertEqual(cfg['frequency'],'weekly');self.assertEqual(cfg['retention'],2);self.assertTrue(cfg['encrypted']);self.assertNotEqual(cfg['directory'],str(self.dest));self.assertEqual(cfg['last_slot'],'')
        self.assertEqual(len(cfg['history']),1);self.assertTrue(cfg['history'][0]['restored']);self.assertEqual(cfg['history'][0]['path'],str(first));self.assertTrue(first.exists())
        restored_app=SimpleNamespace(data=data,store=Store(root,data,self.log),backup_gate=WriteBarrier(),log=self.log)
        r=BackupService(restored_app);self.addCleanup(r.close);self.assertFalse(r.snapshot()['unlocked'])
        r.configure(dict(self.cfg,enabled=False,encrypted=True,password=PASSWORD,retention=1));self.run_job(r,True);self.run_job(r,True);self.assertTrue(first.exists(),'restored history must not delete source archives')

    def test_encryption_failure_publishes_no_plain_archive(self):
        s=self.service();s.configure(dict(self.cfg,encrypted=True,password=PASSWORD));old=self.run_job(s,True)
        with patch('sauvegarde.encrypt_file',side_effect=OSError('simulated encryption failure')):
            s.start(True);s.worker.join(20)
        self.assertEqual(s.status['state'],'error');self.assertEqual(list(self.dest.iterdir()),[old]);self.assertEqual(len(s.snapshot()['history']),1)

    def test_dependency_missing_fails_closed(self):
        s=self.service();s.configure(dict(self.cfg,encrypted=True,password=PASSWORD))
        with patch('backup_crypto._aes',side_effect=RuntimeError('missing')):
            s.start();s.worker.join(20)
        self.assertEqual(s.status['state'],'error');self.assertFalse(list(self.dest.iterdir()))
