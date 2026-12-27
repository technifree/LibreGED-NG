"""Vérifie la qualité des données utilisées par le tableau de bord."""
import logging
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from storage import Store

class StatsDashboardTests(unittest.TestCase):
    def test_all_extensions_included_and_recent_entries_navigable(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'Documents';root.mkdir()
            store=Store(root,Path(folder)/'data',logging.getLogger('test.stats'))
            with store._connect() as db:
                for i in range(19):
                    name=f'file_{i}.type{i}'
                    db.execute('INSERT INTO files(path,name,ext,size,mtime_ns,content) VALUES(?,?,?,?,?,?)',
                               (name,name,f'.type{i}',100+i,1700000000000000000+i,''))
            (root/'Sous-dossier').mkdir()
            info=store.stats()
            self.assertEqual(info['files'],19)
            self.assertEqual(info['folders'],1)
            self.assertEqual(len(info['extensions']),19)
            self.assertEqual(sum(x['n'] for x in info['extensions']),info['files'])
            self.assertEqual(len(info['recent']),10)
            self.assertIn('ext',info['recent'][0])
            self.assertIn('size',info['recent'][0])
            self.assertIn('mtime_ns',info['recent'][0])
            self.assertEqual(info['recent'][0]['name'],'file_18.type18')

if __name__=='__main__':unittest.main()
