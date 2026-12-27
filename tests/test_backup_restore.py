from contextlib import closing
import hashlib
import json
import logging
import os
import sqlite3
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from pathlib import Path
from storage import Store
from access_control import AccessControl
from runtime_profile import ProfileLock, save_profile, load_profile
from sauvegarde import backup, restore, verify, safe_name

class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'docs';self.data=self.base/'data';self.out=self.base/'backup.zip'
        self.store=Store(self.root,self.data,logging.getLogger('backup-test'))
        AccessControl(self.store,logging.getLogger('backup-test'))
        (self.root/'Vide').mkdir();(self.root/'Contrats').mkdir()
        self.doc=self.root/'Contrats'/'Facture é.txt';self.doc.write_bytes(b'current')
        self.store.index_file('Contrats/Facture é.txt');self.store.set_metadata('Contrats/Facture é.txt',{'tags':'Test','comment':'test'})
        self.store.set_folder_color('Contrats','blue')
        (self.data/'native-versions').mkdir();(self.data/'native-versions'/'ancienne.bin').write_bytes(b'original')
        (self.data/'trash').mkdir();(self.data/'trash'/'deleted').write_bytes(b'deleted')
        (self.data/'cache').mkdir();(self.data/'cache'/'temp').write_bytes(b'cache')
        (self.data/'libreged.log').write_text('private log')
        save_profile(self.data,self.root,{'mode':'local'})
    def create(self): return backup(self.root,self.data,self.out)
    def test_round_trip(self):
        self.create();self.assertGreater(verify(self.out),5)
        r=self.base/'restored';d=self.base/'restored-data';restore(self.out,r,d)
        self.assertEqual((r/'Contrats'/'Facture é.txt').read_bytes(),b'current')
        self.assertEqual((r/'Contrats'/'Facture é.txt').stat().st_mtime_ns,self.doc.stat().st_mtime_ns)
        self.assertTrue((r/'Vide').is_dir());self.assertEqual((d/'native-versions'/'ancienne.bin').read_bytes(),b'original')
        self.assertEqual((d/'trash'/'deleted').read_bytes(),b'deleted')
        self.assertFalse((d/'cache').exists());self.assertFalse((d/'libreged.log').exists())
        self.assertEqual(load_profile(d)['root'],str(r));self.assertEqual(load_profile(d)['setup'],{'mode':'local'})
        with closing(sqlite3.connect(d/'ged.sqlite3')) as c, c:
            self.assertEqual(c.execute('SELECT tags,comment FROM meta').fetchone(),('Test','test'))
            self.assertEqual(c.execute('SELECT color FROM folder_colors').fetchone(),('blue',))
            self.assertTrue(c.execute("SELECT 1 FROM sqlite_master WHERE name='access_profiles'").fetchone())
    def test_zip_names_after_windows_normalization(self):
        original=zipfile.ZipInfo.from_file
        def windows_info(*args,**kwargs):
            info=original(*args,**kwargs)
            info.orig_filename=info.filename.replace('/', '\\')
            return info
        with patch.object(zipfile.ZipInfo,'from_file',side_effect=windows_info):
            self.create()
        with zipfile.ZipFile(self.out) as archive:
            self.assertIsNone(archive.testzip())
            self.assertTrue(all('\\' not in name for name in archive.namelist()))
            self.assertIn('data/ged.sqlite3',archive.namelist())
        verify(self.out)
        restore(self.out,self.base/'restored',self.base/'restored-data')
        self.assertEqual((self.base/'restored/Contrats/Facture é.txt').read_bytes(),b'current')

    def test_publish_sync_requires_writable_descriptor(self):
        # Emulate Windows rejecting a read-only descriptor at the sync stage.
        real_fsync = os.fsync
        calls = []
        def writable_fsync(fd):
            os.write(fd, b'')  # Check write access without changing file contents.
            calls.append(fd)
            real_fsync(fd)
        with patch('sauvegarde.os.fsync', side_effect=writable_fsync):
            self.create()
        self.assertTrue(calls)
        verify(self.out)
        restore(self.out,self.base/'restored',self.base/'restored-data')
        self.assertEqual((self.base/'restored/Contrats/Facture é.txt').read_bytes(),b'current')

    def test_active_profile_refused(self):
        with ProfileLock(self.data):
            with self.assertRaises(RuntimeError): self.create()
        self.assertFalse(self.out.exists())
    def test_no_overwrite(self):
        self.create();previous=self.out.read_bytes()
        with self.assertRaises(FileExistsError): self.create()
        self.assertEqual(self.out.read_bytes(),previous)
        with self.assertRaises(FileExistsError): restore(self.out,self.root,self.base/'restored-data')
        self.assertEqual(self.doc.read_bytes(),b'current')
    def test_nested_and_wrong_profile(self):
        with self.assertRaises(ValueError): backup(self.root,self.data,self.root/'backup.zip')
        other=self.base/'other';other.mkdir()
        with self.assertRaises(ValueError): backup(other,self.data,self.out)
    def test_tampered_archive(self):
        self.create();bad=self.base/'bad.zip'
        with zipfile.ZipFile(self.out) as src,zipfile.ZipFile(bad,'w') as dst:
            for i in src.infolist(): dst.writestr(i,b'tampered' if i.filename=='Documents/Contrats/Facture é.txt' else src.read(i))
        with self.assertRaises(ValueError): verify(bad)
        r=self.base/'new';d=self.base/'new-data'
        with self.assertRaises(ValueError): restore(bad,r,d)
        self.assertFalse(r.exists());self.assertFalse(d.exists())
    def test_traversal_and_windows_paths(self):
        for name in ('Documents/../outside','/etc/passwd','Documents/C:evil','Documents/a\\b','Documents/CON','Documents/a//b','data/cache/test','Documents/a?b'):
            with self.subTest(name=name),self.assertRaises(ValueError): safe_name(name)
    def test_symlink_refused(self):
        try: (self.root/'link').symlink_to(self.doc)
        except OSError: self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError): self.create()
        self.assertFalse(self.out.exists())
    def test_portable_collision(self):
        a=self.root/'Test';a.write_bytes(b'a');b=self.root/'test'
        if b.exists(): self.skipTest('case insensitive filesystem')
        b.write_bytes(b'b')
        with self.assertRaises(ValueError): self.create()
        self.assertFalse(self.out.exists())
    def test_legacy_archive_refused(self):
        with zipfile.ZipFile(self.out,'w') as z: z.writestr('Documents/a','data')
        with self.assertRaises(ValueError): verify(self.out)
    def test_unsafe_archive_refused(self):
        with zipfile.ZipFile(self.out,'w') as z:
            entries={'Documents/':None,'data/ged.sqlite3':hashlib.sha256(b'bad').hexdigest(),'Documents/../../evil':hashlib.sha256(b'evil').hexdigest()}
            z.writestr('Documents/','');z.writestr('data/ged.sqlite3',b'bad');z.writestr('Documents/../../evil',b'evil');z.writestr('manifest.json',json.dumps({'format':1,'entries':entries,'mtime_ns':dict.fromkeys(entries,0)}))
        with self.assertRaises(ValueError): restore(self.out,self.base/'r',self.base/'d')
        self.assertFalse((self.base/'r').exists());self.assertFalse((self.base/'d').exists())
    def test_invalid_sqlite_cleanup(self):
        self.create();bad=self.base/'bad.zip'
        with zipfile.ZipFile(self.out) as src,zipfile.ZipFile(bad,'w') as dst:
            manifest=json.loads(src.read('manifest.json'));manifest['entries']['data/ged.sqlite3']=hashlib.sha256(b'bad').hexdigest()
            for i in src.infolist():
                content=b'bad' if i.filename=='data/ged.sqlite3' else json.dumps(manifest).encode() if i.filename=='manifest.json' else src.read(i)
                dst.writestr(i,content)
        r=self.base/'r';d=self.base/'d'
        with self.assertRaises(sqlite3.DatabaseError): restore(bad,r,d)
        self.assertFalse(r.exists());self.assertFalse(d.exists())
