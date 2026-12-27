import tempfile,unittest,threading,logging
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from types import SimpleNamespace
from storage import Store
from runtime_profile import ProfileLock,save_profile
from backup_service import BackupService,WriteBarrier,slot
from sauvegarde import verify

class BackupServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.data=self.base/'data';self.root=self.base/'docs';self.dest=self.base/'out'
        self.log=logging.getLogger('backup-service-test');self.store=Store(self.root,self.data,self.log)
        (self.root/'test.txt').write_text('test');self.store.index_file('test.txt');save_profile(self.data,self.root)
        self.app=SimpleNamespace(data=self.data,store=self.store,backup_gate=WriteBarrier(),log=self.log)
        self.s=BackupService(self.app);self.addCleanup(self.s.close)
        self.s.configure(dict(directory=str(self.dest),enabled=False,frequency='daily',hour='22:00',retention=1))
    def run_job(self,automatic=False):
        self.s.start(automatic);self.s.worker.join(10);self.assertEqual(self.s.status['state'],'success',self.s.status)
    def test_live_locked_profile(self):
        with ProfileLock(self.data):self.run_job()
        r=self.s.snapshot()['history'][0];self.assertGreater(verify(r['path']),0)
        self.assertEqual(BackupService(self.app).snapshot()['history'][0]['path'],r['path'])
    def test_rotation_manual_preserved(self):
        self.run_job();manual=Path(self.s.snapshot()['history'][0]['path'])
        self.run_job(True);old=Path(self.s.snapshot()['history'][0]['path'])
        other=self.dest/'unknown.zip';other.write_bytes(b'other')
        self.run_job(True);self.assertFalse(old.exists());self.assertTrue(manual.exists());self.assertTrue(other.exists())
    def test_failed_backup_does_not_rotate(self):
        self.run_job(True);old=Path(self.s.snapshot()['history'][0]['path'])
        with patch('backup_service.backup',side_effect=OSError('disk full')):
            self.s.start(True);self.s.worker.join(10)
        self.assertEqual(self.s.status['state'],'error');self.assertTrue(old.exists())
    def test_slots(self):
        now=datetime(2026,12,24,10,0)
        self.assertEqual(slot(now,'daily','22:00'),'2026-12-23T22:00')
        self.assertEqual(slot(now,'weekly','22:00'),'2026-12-21T22:00')
        self.assertEqual(slot(now,'monthly','22:00'),'2026-12-01T22:00')
    def test_schedule_catchup(self):
        self.s.config.update(enabled=True,last_slot='2026-12-20T22:00')
        self.s.tick(datetime(2026,12,24,10));self.s.worker.join(10)
        self.assertEqual(self.s.status['state'],'success');self.assertEqual(self.s.config['last_slot'],'2026-12-23T22:00')
        self.s.tick(datetime(2026,12,24,10));self.assertEqual(len(self.s.snapshot()['history']),1)
    def test_unlock_never_starts_plaintext(self):
        with self.assertRaises(ValueError):self.s.unlock('secret',True)
        self.assertIsNone(self.s.worker);self.assertEqual(self.s.snapshot()['history'],[])
    def test_invalid_location(self):
        with self.assertRaises(ValueError):self.s.directory(str(self.root/'backup'))
    def test_waits_for_index(self):
        self.store.job['running']=True;self.s.start();self.assertEqual(self.s.status['state'],'running')
        with self.store.lock:self.store.job['running']=False
        self.s.worker.join(10);self.assertEqual(self.s.status['state'],'success')

    def test_write_barrier(self):
        gate=self.app.backup_gate;entered=threading.Event()
        def snapshot():
            with gate.snapshot():entered.set();release.wait(5)
        release=threading.Event()
        with gate.request() as allowed:
            self.assertTrue(allowed)
            with gate.request() as other:self.assertTrue(other)
            th=threading.Thread(target=snapshot);th.start()
            self.assertFalse(entered.wait(.1))
        self.assertTrue(entered.wait(2))
        with gate.request() as allowed:self.assertFalse(allowed)
        release.set();th.join(2)
        with gate.request() as allowed:self.assertTrue(allowed)

    def test_auto_destination_restores_without_overwriting(self):
        self.run_job(); archive=self.s.snapshot()['history'][0]['path']
        payload={'action':'restore','archive':archive,'auto_destination':True}
        self.s.recover(payload);self.s.worker.join(10)
        status=self.s.snapshot()['recovery'];self.assertEqual(status['state'],'success',status)
        target=Path(status['destination']);self.assertEqual(target.parent,self.data.parent)
        self.assertEqual((target/'Documents'/'test.txt').read_text(),'test')
        self.assertEqual((self.root/'test.txt').read_text(),'test')
        self.s.recover(payload);self.s.worker.join(10)
        self.assertEqual(self.s.snapshot()['recovery']['state'],'success')
        self.assertNotEqual(self.s.snapshot()['recovery']['destination'],str(target))
        self.assertTrue(target.is_dir())
    def test_automatic_destination_does_not_override_explicit_location(self):
        self.run_job();archive=self.s.snapshot()['history'][0]['path']
        with self.assertRaises(ValueError):
            self.s.recover({'action':'restore','archive':archive,'auto_destination':True,'destination':str(self.root/'nested')})
        self.assertFalse((self.root/'nested').exists())
        with self.assertRaises(ValueError):
            self.s.recover({'action':'restore','archive':archive})
