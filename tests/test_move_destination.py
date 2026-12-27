"""Déplacements vers un répertoire choisi : préservation, collision et cycle."""
from pathlib import Path
import logging
import tempfile
import unittest
from storage import Store,BadPath

class MoveDestinationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        base=Path(self.tmp.name)
        self.root=base/'Documents';self.root.mkdir()
        (self.root/'Compta'/'2026').mkdir(parents=True)
        (self.root/'Archives').mkdir()
        (self.root/'Compta'/'2026'/'facture.pdf').write_bytes(b'%PDF-1.4\n')
        self.store=Store(self.root,base/'data',logging.getLogger('test-move'))
    def tearDown(self):self.tmp.cleanup()
    def test_move_keeps_name_and_contents(self):
        item=self.store.move('Compta/2026/facture.pdf','Archives/facture.pdf')
        self.assertEqual(item['path'],'Archives/facture.pdf')
        self.assertEqual((self.root/'Archives'/'facture.pdf').read_bytes(),b'%PDF-1.4\n')
        self.assertFalse((self.root/'Compta'/'2026'/'facture.pdf').exists())
    def test_existing_name_cannot_be_overwritten(self):
        (self.root/'Archives'/'facture.pdf').write_bytes(b'already exists')
        with self.assertRaises(FileExistsError):
            self.store.move('Compta/2026/facture.pdf','Archives/facture.pdf')
        self.assertEqual((self.root/'Archives'/'facture.pdf').read_bytes(),b'already exists')
        self.assertTrue((self.root/'Compta'/'2026'/'facture.pdf').exists())
    def test_cannot_move_folder_into_its_descendant(self):
        with self.assertRaises(BadPath):self.store.move('Compta','Compta/2026/Compta')
        self.assertTrue((self.root/'Compta'/'2026'/'facture.pdf').exists())

if __name__=='__main__':unittest.main()
