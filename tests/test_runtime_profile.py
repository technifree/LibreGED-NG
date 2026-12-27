import tempfile
import unittest
from pathlib import Path
from runtime_profile import ProfileLock, installed_root, save_profile

class RuntimeProfileTests(unittest.TestCase):
    def test_lock_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            with ProfileLock(d):
                with self.assertRaises(RuntimeError):
                    with ProfileLock(d): pass
            with ProfileLock(d): pass

    def test_persistent_root(self):
        with tempfile.TemporaryDirectory() as d:
            data=Path(d)/'data'; root=Path(d)/'docs'; root.mkdir()
            with ProfileLock(data):
                self.assertTrue(installed_root(data,root).samefile(root))
                save_profile(data,root)
                self.assertTrue(installed_root(data).samefile(root))
                with self.assertRaises(ValueError): installed_root(data,Path(d)/'other')
                root.rmdir()
                with self.assertRaises(ValueError): installed_root(data)
