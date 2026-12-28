import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from storage import Store, StorageUnavailable
from server_service import MountGuard
from sauvegarde import backup


class StorageGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = Store(self.base/'docs', self.base/'data', logging.getLogger('storage-guard-test'))
        (self.store.root/'a.txt').write_text('document')
        self.store.index_file('a.txt')

    def entries(self):
        with self.store._connect() as c:
            return [r[0] for r in c.execute('SELECT path FROM files')]

    def test_incomplete_walk_preserves_index(self):
        def incomplete(*args, **kwargs):
            kwargs['onerror'](OSError('NAS unavailable'))
            return iter(())
        with patch('storage.os.walk', side_effect=incomplete):
            self.store._scan()
        self.assertEqual(self.entries(), ['a.txt'])
        self.assertEqual(self.store.job['phase'], 'error')

    def test_complete_walk_removes_deleted_document(self):
        (self.store.root/'a.txt').unlink()
        self.store._scan()
        self.assertEqual(self.entries(), [])
        self.assertEqual(self.store.job['phase'], 'done')

    def test_mount_loss_latches_until_restart(self):
        with patch('server_service.require_mount', return_value=self.store.root):
            guard = MountGuard(self.store.root, self.store.root)
            guard()
        with patch('server_service.require_mount', side_effect=ValueError('missing')):
            with self.assertRaises(StorageUnavailable): guard()
        with patch('server_service.require_mount', return_value=self.store.root):
            with self.assertRaises(StorageUnavailable): guard()
            MountGuard(self.store.root, self.store.root)()
        self.store.storage_guard = guard
        with self.assertRaises(StorageUnavailable): self.store.safe('a.txt')
        with self.assertRaises(StorageUnavailable): self.store.index()
        self.assertEqual(self.entries(), ['a.txt'])

    def test_mount_replacement_latches(self):
        with patch('server_service.require_mount', return_value=self.store.root):
            guard = MountGuard(self.store.root, self.store.root)
            with patch.object(guard, '_identity', return_value=(-1,-1,-1,-1)):
                with self.assertRaises(StorageUnavailable): guard()

    def test_loss_before_cleanup_preserves_index(self):
        (self.store.root/'a.txt').unlink()
        def unavailable(): raise StorageUnavailable('missing')
        self.store.storage_guard = unavailable
        self.store._scan()
        self.assertEqual(self.entries(), ['a.txt'])
        self.assertEqual(self.store.job['phase'], 'error')

    def test_backup_guard_rejects_publication(self):
        out = self.base/'backup.zip'
        def fail(): raise StorageUnavailable('missing')
        def progress(stage, done, total):
            if stage == 'verify': self.store.storage_guard = fail
        with self.assertRaises(StorageUnavailable):
            backup(self.store.root, self.store.data, out, progress=progress, storage_check=self.store.check_storage)
        self.assertFalse(out.exists())
        self.assertFalse(list(self.base.glob('.libreged-*.tmp')))

    def test_api_unavailable_returns_503(self):
        import threading
        import urllib.request
        import urllib.error
        from server import Application, Server
        app = Application(self.store.root,self.store.data,isolated_log=True)
        def fail(): raise StorageUnavailable('NAS unavailable')
        app.store.storage_guard = fail
        server = Server(('127.0.0.1',0),app)
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            base = 'http://127.0.0.1:'+str(server.server_address[1])
            with self.assertRaises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(base+'/api/list',timeout=5)
            self.assertEqual(err.exception.code,503)
            err.exception.close()
            with urllib.request.urlopen(base+'/api/native/health',timeout=5) as response:
                self.assertEqual(response.status,200)
        finally:
            server.shutdown();server.server_close();worker.join(5);app.backups.close();app.close_logs()
