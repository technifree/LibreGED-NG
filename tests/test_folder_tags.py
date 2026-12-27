"""Régression des tags de dossier hérités : aucun document utilisateur touché."""
import logging
import tempfile
import threading
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from storage import Store

class FolderTagsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        base=Path(self.tmp.name)
        self.root=base/'Documents';self.root.mkdir()
        for name in ('Source','Destination','Source/Sous','Source2','Vide'):(self.root/name).mkdir(parents=True,exist_ok=True)
        for path in ('Source/document.txt','Source/Sous/autre.txt','Destination/existant.txt','Source2/hors.txt'):
            f=self.root/path;f.write_text('Document fictif de validation',encoding='utf-8')
        self.store=Store(self.root,base/'data',logging.getLogger('libreged-tests-tags'))
        self.store.index()
        self.wait_index()
    def tearDown(self):
        for _ in range(300):
            if not self.store.job['running']:break
            threading.Event().wait(.02)
        self.tmp.cleanup()
    def wait_index(self):
        for _ in range(300):
            if not self.store.job['running']:break
            threading.Event().wait(.02)
        self.assertFalse(self.store.job['running'])
        self.assertEqual(self.store.job['phase'],'done',self.store.job)
    def test_folder_tags_inherited_by_direct_files_and_subfolders(self):
        self.store.set_metadata('Source',{'tags':'Projet, Factures'})
        own=self.store.metadata('Source')
        self.assertTrue(own['folder']);self.assertEqual(own['tags'],'Projet, Factures')
        self.assertEqual(self.store.metadata('Source/document.txt')['inherited_tags'],['Projet','Factures'])
        self.assertEqual(self.store.metadata('Source/Sous/autre.txt')['effective_tags'],['Projet','Factures'])
        self.assertEqual(self.store.metadata('Source2/hors.txt')['effective_tags'],[])

    def test_moved_file_loses_old_inherited_tags_keeps_own_and_gains_destination(self):
        self.store.set_metadata('Source',{'tags':'Ancien, Famille'})
        self.store.set_metadata('Destination',{'tags':'Nouveau, Factures'})
        self.store.set_metadata('Source/document.txt',{'tags':'Personnel, Ancien'})
        moved=self.store.move('Source/document.txt','Destination/document.txt')
        self.assertEqual(moved['path'],'Destination/document.txt')
        current=self.store.metadata(moved['path'])
        self.assertEqual(current['tags'],'Personnel, Ancien')
        self.assertEqual(current['inherited_tags'],['Nouveau','Factures'])
        # « Ancien » reste parce que c'était également un tag individuel.
        self.assertEqual(current['effective_tags'],['Nouveau','Factures','Personnel','Ancien'])
        self.assertEqual(self.store.metadata('Source/Sous/autre.txt')['effective_tags'],['Ancien','Famille'])
        self.assertEqual(self.store.search('',tag='Famille')[0]['path'],'Source/Sous/autre.txt')
        self.assertFalse(any(r['path']=='Destination/document.txt' for r in self.store.search('',tag='Famille')))

    def test_inheritance_updates_dynamically_and_deduplicates_case(self):
        self.store.set_metadata('Source',{'tags':'Agence, Important'})
        self.store.set_metadata('Source/Sous',{'tags':'important, Contrat'})
        self.store.set_metadata('Source/Sous/autre.txt',{'tags':'CONTRAT, Personnel'})
        doc=self.store.metadata('Source/Sous/autre.txt')
        self.assertEqual(doc['effective_tags'],['Agence','Important','Contrat','Personnel'])
        self.store.set_metadata('Source',{'tags':'Nouvelle valeur'})
        self.assertEqual(self.store.metadata('Source/Sous/autre.txt')['effective_tags'],['Nouvelle valeur','important','Contrat','Personnel'])

    def test_moves_and_renames_of_tagged_folders(self):
        self.store.set_metadata('Source',{'tags':'Parent'})
        self.store.set_metadata('Source/Sous',{'tags':'Enfant'})
        self.store.set_metadata('Destination',{'tags':'Destination'})
        self.store.move('Source','Destination/Source')
        file=self.store.metadata('Destination/Source/Sous/autre.txt')
        self.assertEqual(file['effective_tags'],['Destination','Parent','Enfant'])
        self.store.move('Destination/Source','Renomme')
        self.assertEqual(self.store.metadata('Renomme/Sous/autre.txt')['effective_tags'],['Parent','Enfant'])
        self.assertEqual(self.store.metadata('Renomme/Sous')['tags'],'Enfant')

    def test_deleting_folder_tag_removes_inheritance_without_rewriting_file(self):
        self.store.set_metadata('Source',{'tags':'Dossier seul'})
        self.store.set_metadata('Source/document.txt',{'tags':'Individuel'})
        self.store.set_metadata('Source',{'tags':''})
        meta=self.store.metadata('Source/document.txt')
        self.assertEqual(meta['tags'],'Individuel')
        self.assertEqual(meta['effective_tags'],['Individuel'])

    def test_trash_restores_folder_tags_and_file_tags(self):
        self.store.set_metadata('Source',{'tags':'Dossier'})
        self.store.set_metadata('Source/Sous',{'tags':'Sous-dossier'})
        self.store.set_metadata('Source/Sous/autre.txt',{'tags':'Unique'})
        ident=self.store.delete('Source')
        self.assertEqual(self.store.metadata('Destination/existant.txt')['effective_tags'],[])
        self.store.restore(ident)
        self.assertEqual(self.store.metadata('Source/Sous/autre.txt')['effective_tags'],['Dossier','Sous-dossier','Unique'])

    def test_search_by_inherited_tags_and_cloud_stats(self):
        self.store.set_metadata('Source',{'tags':'Recettes, Maison'})
        self.store.set_metadata('Source/Sous',{'tags':'Maison'})
        self.store.set_metadata('Source/Sous/autre.txt',{'tags':'Maison, Individuel'})
        tagged=self.store.search('',tag='maison')
        self.assertEqual({r['path'] for r in tagged},{'Source/document.txt','Source/Sous/autre.txt'})
        self.assertEqual({r['path'] for r in self.store.search('Recettes')},{'Source/document.txt','Source/Sous/autre.txt'})
        # Recherche par mot-clé de dossier, sans mot-clé dans le nom du fichier.
        self.assertEqual({r['path'] for r in self.store.search('Recettes',tag='Maison')},{'Source/document.txt','Source/Sous/autre.txt'})
        stats={v['tag']:v['count'] for v in self.store.tag_stats()}
        self.assertEqual(stats['Maison'],2);self.assertEqual(stats['Recettes'],2)
        self.assertEqual(stats['Individuel'],1)

    def test_empty_folder_tags_still_appear_in_suggestions(self):
        self.store.set_metadata('Vide',{'tags':'À classer'})
        stats={v['tag']:v['count'] for v in self.store.tag_stats()}
        self.assertEqual(stats['À classer'],0)
        self.assertIn('À classer',self.store.tags())

    def test_root_folder_tag_and_no_false_prefix_match(self):
        self.store.set_metadata('',{'tags':'Bibliothèque'})
        self.assertEqual(self.store.metadata('')['inherited_tags'],[])
        self.store.set_metadata('Source',{'tags':'Privé'})
        a=self.store.metadata('Source/document.txt')['effective_tags']
        b=self.store.metadata('Source2/hors.txt')['effective_tags']
        self.assertEqual(a,['Bibliothèque','Privé'])
        self.assertEqual(b,['Bibliothèque'])
        self.assertEqual(len(self.store.search('',tag='Bibliothèque')),4)
        self.assertEqual(len(self.store.search('',tag='Privé')),2)

if __name__=='__main__':unittest.main()
