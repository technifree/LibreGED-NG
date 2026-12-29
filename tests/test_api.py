"""Tests d'intégration sur bibliothèque temporaire, sans toucher aux documents réels."""
import http.cookiejar
import json
import subprocess
import zipfile
import sqlite3
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server
from storage import BadPath

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)/'documents';cls.root.mkdir()
        cls.data=Path(cls.temp.name)/'data'
        (cls.root/'Texte.txt').write_text('LibreGED démonstration recherche recoupement',encoding='utf-8')
        (cls.root/'Archives').mkdir()
        (cls.root/'Archives'/'journal.md').write_text('Dossier archive local',encoding='utf-8')
        cls.app=Application(cls.root,cls.data)
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.port=cls.server.server_address[1]
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.jar=http.cookiejar.CookieJar()
        cls.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cls.jar))
        data=cls.get('bootstrap');cls.csrf=data['csrf']
        cls.app.store.index()
        for _ in range(100):
            if not cls.app.store.job['running']:break
            threading.Event().wait(.04)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.temp.cleanup()
    @classmethod
    def request(cls,path,method='GET',data=None,raw=False,headers=None):
        head={'Origin':cls.base,'X-LibreGED-CSRF':cls.csrf} if method=='POST' else {}
        head.update(headers or {})
        if data is not None and not raw:
            data=json.dumps(data).encode('utf-8');head['Content-Type']='application/json'
        req=urllib.request.Request(cls.base+'/api/'+path,data=data,headers=head,method=method)
        try:
            with cls.opener.open(req,timeout=12) as res:
                content=res.read();return content if raw else json.loads(content)
        except urllib.error.HTTPError as exc:
            return {'status':exc.code,'error':json.loads(exc.read()).get('error','')}
    @classmethod
    def get(cls,path):return cls.request(path)
    @classmethod
    def post(cls,path,data):return cls.request(path,'POST',data)
    def test_legal_documents_are_read_only_and_confined(self):
        import server
        with tempfile.TemporaryDirectory() as name:
            base=Path(name); (base/'legal'/'component').mkdir(parents=True)
            (base/'LICENSE').write_text('MIT License',encoding='utf-8')
            (base/'THIRD_PARTY_NOTICES.md').write_text('Notices',encoding='utf-8')
            (base/'legal'/'component'/'1-LICENSE').write_text('Third party',encoding='utf-8')
            (base/'legal'/'component'/'METADATA.txt').write_text('Not a notice',encoding='utf-8')
            with patch.object(server,'BASE',base):
                items=self.get('legal')['documents']
                self.assertEqual([x['title'] for x in items],['LICENSE','THIRD_PARTY_NOTICES.md','component/1-LICENSE'])
                self.assertEqual(self.get('legal/document?id=2')['text'],'Third party')
                self.assertEqual(self.get('legal/document?id=../../profile.json')['status'],404)
                self.assertEqual(self.get('legal/document?id=999')['status'],404)

    @unittest.skipIf(sys.platform=='win32','POSIX bundle symlink layout')
    def test_static_resources_symlinked_bundle(self):
        import server
        with tempfile.TemporaryDirectory() as name:
            base=Path(name); resources=base/'Resources/web'; resources.mkdir(parents=True)
            frameworks=base/'Frameworks'; frameworks.mkdir()
            (resources/'index.html').write_text('bundle index',encoding='utf-8')
            (frameworks/'web').symlink_to(resources,target_is_directory=True)
            (base/'private.txt').write_text('private',encoding='utf-8')
            (resources/'escape.html').symlink_to(base/'private.txt')
            with patch.object(server,'WEB',frameworks/'web'):
                with self.opener.open(self.base+'/',timeout=5) as response:
                    self.assertEqual(response.read(),b'bundle index')
                with self.assertRaises(urllib.error.HTTPError) as error:
                    self.opener.open(self.base+'/escape.html',timeout=5)
                self.assertEqual(error.exception.code,404)

    def test_01_bootstrap(self):
        self.assertTrue(self.get('bootstrap')['auth'])
    def test_02_browse(self):
        items=self.get('list')['items'];self.assertIn('Texte.txt',[x['name'] for x in items])
    def test_03_preview_text(self):
        data=self.get('preview?path=Texte.txt');self.assertEqual(data['kind'],'text');self.assertIn('démonstration',data['text'])
    def test_04_search(self):
        self.assertIn('Texte.txt',[r['name'] for r in self.get('search?q=recoupement')['items']])
    def test_05_security_traversal(self):
        self.assertEqual(self.get('list?path=..%2F')['status'],400)
        self.assertEqual(self.get('list?path=%2Fetc')['status'],400)
        self.assertEqual(self.get('list?path=..%5C')['status'],400)
    def test_06_symlinks(self):
        target=Path(self.temp.name)/'secret.txt';target.write_text('Secret')
        link=self.root/'symlink'
        try:link.symlink_to(target)
        except OSError:self.skipTest('Symlinks indisponibles')
        self.assertEqual(self.get('preview?path=symlink')['status'],400)
    def test_07_csrf(self):
        request=urllib.request.Request(self.base+'/api/mkdir',data=b'{"parent":"","name":"Interdit"}',headers={'Content-Type':'application/json','Origin':self.base},method='POST')
        with self.assertRaises(urllib.error.HTTPError) as context:self.opener.open(request)
        self.assertEqual(context.exception.code,403)
        self.assertFalse((self.root/'Interdit').exists())
    def test_08_mutations(self):
        self.assertIn('item',self.post('mkdir',{'parent':'','name':'Dossier_%'}))
        self.assertIn('item',self.post('move',{'source':'Texte.txt','destination':'Dossier_%/Texte.txt'}))
        self.assertTrue((self.root/'Dossier_%'/'Texte.txt').exists())
        self.assertIn('meta',self.post('meta',{'path':'Dossier_%/Texte.txt','meta':{'author':'Auteur','tags':'GED, test','comment':'Conservé','version':'2'}}))
        self.assertIn('item',self.post('move',{'source':'Dossier_%','destination':'Dossier_new'}))
        self.assertEqual(self.get('meta?path=Dossier_new%2FTexte.txt')['meta']['author'],'Auteur')
        self.assertIn('GED',self.get('tags')['tags'])
        self.assertTrue((self.root/'Archives'/'journal.md').exists())
    def test_09_upload(self):
        b=b'Fichier importe en API'
        x=self.request('upload?folder=Archives&name=depot.txt','POST',b,raw=True,headers={'Content-Type':'application/octet-stream'})
        self.assertEqual(json.loads(x)['item']['name'],'depot.txt')
        self.assertEqual((self.root/'Archives'/'depot.txt').read_bytes(),b)
        self.assertEqual(self.request('upload?folder=Archives&name=depot.txt','POST',b,raw=True,headers={'Content-Type':'application/octet-stream'})['status'],409)
    def test_10_metadata_export(self):
        exported=self.get('metadata-export');self.assertEqual(exported['format'],'LibreGED-Web-meta-v1')
        self.assertTrue(exported['metadata'])
    def test_11_delete(self):
        self.assertTrue(self.post('delete',{'path':'Dossier_new'})['ok']);self.assertFalse((self.root/'Dossier_new').exists())
        self.assertTrue((self.root/'Archives'/'journal.md').exists())
    def test_12_bad_filename(self):
        self.assertEqual(self.post('mkdir',{'parent':'','name':'../evil'})['status'],400)
        self.assertEqual(self.post('mkdir',{'parent':'','name':'a:b'})['status'],400)
    def test_13_file_content(self):
        content=self.request('file?path=Archives%2Fjournal.md',raw=True)
        self.assertEqual(content,b'Dossier archive local')

    def test_14_restore_from_trash(self):
        items=self.get('trash')['items']
        restored=next(x for x in items if x['original_path']=='Dossier_new')
        result=self.post('restore',{'id':restored['id']})
        self.assertIn('item',result)
        self.assertTrue((self.root/'Dossier_new'/'Texte.txt').is_file())
        self.assertEqual(self.get('meta?path=Dossier_new%2FTexte.txt')['meta']['tags'],'GED, test')
    def test_15_range_requests(self):
        head={'Range':'bytes=0-6'}
        content=self.request('file?path=Archives%2Fjournal.md',raw=True,headers=head)
        self.assertEqual(content,b'Dossier')
    def test_16_office_fallback_and_index(self):
        doc=self.root/'Archives'/'Essai.docx'
        with zipfile.ZipFile(doc,'w') as z:
            z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Automatisation documentaire specialtest123</w:t></w:r></w:p></w:body></w:document>')
        from extraction import extract_text
        self.assertIn('specialtest123',extract_text(doc))
        self.post('reindex',{})
        for _ in range(100):
            if not self.app.store.job['running']:break
            threading.Event().wait(.05)
        result=self.get('search?q=specialtest123')['items']
        self.assertIn('Essai.docx',[item['name'] for item in result])
    def test_17_backup(self):
        # Offline backup uses an independent, stopped library. The API fixture
        # deliberately contains a symlink and is still serving requests.
        from storage import Store
        from runtime_profile import ProfileLock
        from sauvegarde import verify
        with tempfile.TemporaryDirectory() as work:
            base=Path(work);root=base/'docs';data=base/'data';archive=base/'backup.zip'
            Store(root,data,self.app.log)
            (root/'Archives').mkdir();(root/'Archives'/'journal.md').write_text('Test')
            args=[sys.executable,str(Path(__file__).resolve().parents[1]/'sauvegarde.py'),'--root',str(root),'--data',str(data),'--out',str(archive)]
            with ProfileLock(data):
                result=subprocess.run(args,capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0)
                self.assertFalse(archive.exists())
            subprocess.run(args,check=True,capture_output=True,text=True)
            self.assertGreater(verify(archive),2)
            with zipfile.ZipFile(archive) as z:
                self.assertIn('data/ged.sqlite3',z.namelist())
                self.assertIn('Documents/Archives/journal.md',z.namelist())
    def test_18_migration_dry_run_then_import(self):
        old=Path(self.temp.name)/'Old';(old/'files').mkdir(parents=True)
        (old/'files'/'ancien.txt').write_text('Dossier migré')
        with sqlite3.connect(old/'ged.db') as conn:
            conn.execute('CREATE TABLE document_metadata(document_path TEXT,author TEXT,tags TEXT,comment TEXT,version TEXT)')
            conn.execute('INSERT INTO document_metadata VALUES(?,?,?,?,?)',('ancien.txt','Archiviste','ancien','importé','1'))
        conn.close()
        dest=Path(self.temp.name)/'New';data=Path(self.temp.name)/'NewData'
        prog=str(Path(__file__).resolve().parents[1]/'migrer_libreged.py')
        subprocess.run([sys.executable,prog,'--source',str(old),'--root',str(dest),'--data',str(data)],check=True,capture_output=True)
        self.assertFalse((dest/'ancien.txt').exists())
        subprocess.run([sys.executable,prog,'--source',str(old),'--root',str(dest),'--data',str(data),'--apply'],check=True,capture_output=True)
        self.assertEqual((dest/'ancien.txt').read_text(),'Dossier migré')
        from storage import Store
        self.assertEqual(Store(dest,data,self.app.log).metadata('ancien.txt')['author'],'Archiviste')
    def test_19_network_auth_required(self):
        other=Application(self.root,Path(self.temp.name)/'NetworkDb',password='VeryStrongPassword123')
        srv=Server(('127.0.0.1',0),other)
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        origin=f'http://127.0.0.1:{srv.server_address[1]}'
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            with self.assertRaises(urllib.error.HTTPError) as exc:opener.open(origin+'/api/bootstrap')
            self.assertEqual(exc.exception.code,401)
            req=urllib.request.Request(origin+'/api/login',data=json.dumps({'password':'VeryStrongPassword123'}).encode(),headers={'Content-Type':'application/json','Origin':origin},method='POST')
            with opener.open(req) as res:self.assertTrue(json.loads(res.read())['ok'])
            with opener.open(origin+'/api/bootstrap') as res:self.assertTrue(json.loads(res.read())['auth'])
        finally:srv.shutdown();srv.server_close()

    def test_20_client_disconnect_not_an_error(self):
        # Simule l'exception émise par socketserver quand le navigateur
        # coupe une connexion HTTP persistante entre deux requêtes.
        for exc_type in (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            with self.subTest(exception=exc_type.__name__):
                with patch.object(self.app.log,'exception') as report:
                    try:
                        raise exc_type('connexion interrompue')
                    except exc_type:
                        self.server.handle_error(None,('127.0.0.1',12345))
                    report.assert_not_called()

    def test_21_unexpected_http_failure_is_logged(self):
        with patch.object(self.app.log,'exception') as report:
            try:
                raise RuntimeError('panne HTTP simulée')
            except RuntimeError:
                self.server.handle_error(None,('127.0.0.1',12345))
            report.assert_called_once()

    def test_22_office_text_fallback_clear_reason(self):
        with patch.object(self.app,'convert_detailed',return_value=(None,'LibreOffice non disponible pour ce test.')):
            result=self.get('preview?path=Archives%2FEssai.docx')
            self.assertEqual(result['kind'],'text')
            self.assertIn('Automatisation documentaire',result['text'])
            self.assertIn('LibreOffice non disponible',result['message'])

    def test_23_legacy_office_unavailable_is_explained(self):
        doc=self.root/'Archives'/'ancien_fichier.ppt'
        doc.write_bytes(b'Ancien format binaire factice')
        with patch.object(self.app,'convert_detailed',return_value=(None,'LibreOffice absent.')):
            result=self.get('preview?path=Archives%2Fancien_fichier.ppt')
        self.assertEqual(result['kind'],'unsupported')
        self.assertIn('LibreOffice absent',result['reason'])

    def test_24_explicit_plain_text_does_not_call_libreoffice(self):
        with patch.object(self.app,'convert_detailed',side_effect=AssertionError('Conversion inutile')):
            result=self.get('preview?path=Archives%2FEssai.docx&text=1')
        self.assertEqual(result['kind'],'text')
        self.assertIn('specialtest123',result['text'])

    def test_25_search_content_distinct_from_filename(self):
        result=self.get('search?q=specialtest123')['items']
        self.assertTrue(any(row['name']=='Essai.docx' for row in result))

    def test_27_deferred_upload_does_not_reindex_for_every_file(self):
        content=b'A new file requiring indexation'
        with patch.object(self.app.store,'index') as index:
            result=self.request('upload?folder=Archives&name=deferred_example.txt&defer_index=1',
                                'POST',content,raw=True,headers={'Content-Type':'application/octet-stream'})
            self.assertEqual(json.loads(result)['item']['name'],'deferred_example.txt')
            index.assert_not_called()
        self.assertEqual((self.root/'Archives'/'deferred_example.txt').read_bytes(),content)

    def test_28_reindex_reports_measured_progress(self):
        self.post('reindex',{})
        for _ in range(250):
            job=self.get('job')['job']
            if not job['running'] and job['phase'] in ('done','error'):break
            threading.Event().wait(.03)
        self.assertEqual(job['phase'],'done',job)
        self.assertGreater(job['count'],0)
        self.assertEqual(job['done'],job['count'])
        self.assertEqual(job['errors'],0)

    def test_26_search_metadata_author_version(self):
        # Les métadonnées de la bibliothèque active portent sur Essai.docx.
        self.post('meta',{'path':'Archives/Essai.docx','meta':{'author':'ResponsableQualite876','version':'RevUnique98'}})
        self.assertIn('Essai.docx',[x['name'] for x in self.get('search?q=ResponsableQualite876')['items']])
        self.assertIn('Essai.docx',[x['name'] for x in self.get('search?q=RevUnique98')['items']])

if __name__=='__main__':unittest.main()
