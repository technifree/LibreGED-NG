"""Contrôles API tags hérités, import/export JSON et déplacement d'un document."""
import http.cookiejar
import json
import logging
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server

class FolderTagsApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)
        self.root=self.base/'Documents';(self.root/'A').mkdir(parents=True);(self.root/'B').mkdir()
        (self.root/'A'/'texte.txt').write_text('document de test',encoding='utf-8')
        self.app=Application(self.root,self.base/'Data')
        self.srv=Server(('127.0.0.1',0),self.app)
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
        self.origin='http://127.0.0.1:'+str(self.srv.server_address[1])
        self.browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=self.get('bootstrap')['csrf']
        self.app.store.index();self.wait_index()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();
        self.wait_index();self.temp.cleanup()
    def wait_index(self):
        for _ in range(300):
            if not self.app.store.job['running']:break
            threading.Event().wait(.02)
        self.assertFalse(self.app.store.job['running'])
    def request(self,endpoint,method='GET',data=None):
        headers={}
        if data is not None:
            data=json.dumps(data).encode('utf-8')
            headers={'Content-Type':'application/json','Origin':self.origin,'X-LibreGED-CSRF':self.csrf}
        req=urllib.request.Request(self.origin+'/api/'+endpoint,data=data,method=method,headers=headers)
        with self.browser.open(req,timeout=12) as resp:return json.loads(resp.read())
    def get(self,endpoint):return self.request(endpoint)
    def post(self,endpoint,data):return self.request(endpoint,'POST',data)

    def test_01_folder_tags_api_search_and_move(self):
        own=self.post('meta',{'path':'A','meta':{'tags':'Compta, Source'}})['meta']
        self.assertTrue(own['folder']);self.assertEqual(own['tags'],'Compta, Source')
        self.post('meta',{'path':'B','meta':{'tags':'Destination'}})
        self.post('meta',{'path':'A/texte.txt','meta':{'tags':'Individuel'}})
        doc=self.get('meta?path=A%2Ftexte.txt')['meta']
        self.assertEqual(doc['inherited_tags'],['Compta','Source'])
        self.assertEqual(doc['tags'],'Individuel')
        self.assertEqual([x['path'] for x in self.get('search?tag=Compta')['items']],['A/texte.txt'])
        self.assertEqual([x['path'] for x in self.get('search?q=Compta')['items']],['A/texte.txt'])
        self.post('move',{'source':'A/texte.txt','destination':'B/texte.txt'})
        after=self.get('meta?path=B%2Ftexte.txt')['meta']
        self.assertEqual(after['tags'],'Individuel')
        self.assertEqual(after['inherited_tags'],['Destination'])
        self.wait_index()
        self.assertEqual(self.get('search?tag=Compta')['items'],[])
        self.assertEqual([x['path'] for x in self.get('search?tag=Destination')['items']],['B/texte.txt'])
        self.assertEqual(next(x for x in self.get('tags')['stats'] if x['tag']=='Destination')['count'],1)

    def test_03_new_photo_tag_immediately_searchable(self):
        self.post('meta',{'path':'A/texte.txt','meta':{'tags':'photo'}})
        stats=self.get('tags')['stats']
        self.assertIn({'tag':'photo','count':1},stats)
        self.assertEqual([x['path'] for x in self.get('search?tag=photo')['items']],['A/texte.txt'])
        self.assertEqual(self.get('search?tag=absent')['items'],[])

    def test_02_export_import_preserves_folder_tags(self):
        self.post('meta',{'path':'A','meta':{'tags':'Conserver'}})
        payload=self.get('metadata-export')
        self.assertEqual(payload['format'],'LibreGED-Web-meta-v1')
        self.assertTrue(any(x['path']=='A' and x['tags']=='Conserver' for x in payload['metadata']))
        self.post('meta',{'path':'A','meta':{'tags':''}})
        result=self.post('metadata-import',payload)
        self.assertGreaterEqual(result['count'],1)
        self.assertEqual(self.get('meta?path=A')['meta']['tags'],'Conserver')
        self.assertEqual(self.get('meta?path=A%2Ftexte.txt')['meta']['inherited_tags'],['Conserver'])

if __name__=='__main__':unittest.main()
