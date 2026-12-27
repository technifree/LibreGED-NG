import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from portable_mode import MARKER, CONTENT, PREFIX, encode, decode, default_root, executable_base, backup_config
from runtime_profile import save_profile, load_profile, installed_root
from activation import commit_pointer, read_pointer
from setup_profile import prepare_setup
from sauvegarde import restore_backup_settings

class PortableModeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name).resolve()/'Portable folder';self.base.mkdir()
        (self.base/MARKER).write_text(CONTENT,encoding='ascii',newline='\n')
        self.data=self.base/'Data';self.data.mkdir();self.docs=self.base/'Documents';self.docs.mkdir()

    def test_profile_moves_with_folder(self):
        self.assertEqual(default_root(self.data),self.docs)
        save_profile(self.data,self.docs,{'mode':'local'})
        raw=json.loads((self.data/'profile.json').read_text(encoding='utf-8'))
        self.assertEqual(raw['root'],PREFIX+'Documents')
        dest=self.base.with_name('Moved portable folder');shutil.move(str(self.base),str(dest))
        self.assertTrue(installed_root(dest/'Data').samefile(dest/'Documents'))

    def test_external_path_unchanged_and_installed_profile_unchanged(self):
        external=self.base.parent/'external';external.mkdir();save_profile(self.data,external)
        self.assertEqual(load_profile(self.data)['root'],str(external))
        normal=self.base.parent/'normal';normal.mkdir();save_profile(normal,external)
        self.assertEqual(json.loads((normal/'profile.json').read_text())['root'],str(external))

    def test_marker_detection_and_dispatch(self):
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'platform','win32'),patch.object(sys,'executable',str(self.base/'LibreGED-NG.exe')):
            self.assertEqual(executable_base(),self.base)
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'platform','linux'),patch.dict(os.environ,{'APPIMAGE':str(self.base/'LibreGED-NG.AppImage')}):
            self.assertEqual(executable_base(),self.base)
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'platform','darwin'),patch.object(sys,'executable',str(self.base/'LibreGED NG Portable.app/Contents/MacOS/LibreGED-NG')):
            self.assertEqual(executable_base(),self.base)
            (self.base/MARKER).unlink()
            with self.assertRaises(ValueError):executable_base()

    def test_malformed_marker_and_traversal(self):
        for value in (PREFIX+'../outside',PREFIX+'C:/outside',PREFIX+'/outside',PREFIX+'x\\y',PREFIX):
            with self.assertRaises(ValueError,msg=value):decode(self.data,value)
        (self.base/MARKER).write_text('broken')
        with self.assertRaises(ValueError):default_root(self.data)

    def test_pointer_and_backup_settings_move(self):
        candidate=self.base/'Restored/data';candidate.mkdir(parents=True)
        safety=self.base/'Sauvegardes/safety.zip'
        commit_pointer(self.data,candidate,self.data,safety)
        cfg={'directory':str(safety.parent),'history':[{'path':str(safety),'name':'safety.zip'}]}
        encoded=backup_config(self.data,cfg,encode)
        moved=self.base.with_name('Moved');shutil.move(str(self.base),str(moved))
        result=read_pointer(moved/'Data')
        self.assertEqual(result['data'],str(moved/'Restored/data'))
        self.assertEqual(result['previous'],str(moved/'Data'))
        self.assertEqual(result['safety'],str(moved/'Sauvegardes/safety.zip'))
        config=backup_config(moved/'Data',encoded,decode)
        self.assertEqual(config['history'][0]['path'],result['safety'])

    def test_setup_local_only(self):
        web=self.base.parent/'web';web.mkdir()
        payload={'mode':'local','root':str(self.docs)}
        root,settings=prepare_setup(payload,self.data,web,8765)
        self.assertEqual(root,self.docs);self.assertEqual(settings,{'mode':'local'})
        with self.assertRaises(ValueError):prepare_setup(dict(payload,mode='network'),self.data,web,8765)
        bad=self.base/'Runtime';bad.mkdir()
        with self.assertRaises(ValueError):prepare_setup(dict(payload,root=str(bad)),self.data,web,8765)

    def test_restored_history_never_retargets_external_archive(self):
        cfg={'directory':PREFIX+'Sauvegardes','history':[{'path':PREFIX+'Sauvegardes/backup.zip','name':'backup.zip','date':'2026-01-01','size':1}]}
        external=self.base.parent/'restored';external.mkdir();(external/'backup-settings.json').write_text(json.dumps(cfg))
        restore_backup_settings(external)
        result=json.loads((external/'backup-settings.json').read_text())
        self.assertFalse(result['enabled']);self.assertTrue(result['history'][0]['restored']);self.assertEqual(result['history'][0]['path'],'')

if __name__=='__main__':unittest.main()
