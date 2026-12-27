"""Contrôles d'accès HTTP: un lecteur non autorisé ne voit aucune donnée protégée."""
import http.cookiejar
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server

class AccessHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        root=Path(cls.temp.name)/'documents';root.mkdir()
        (root/'Confidentiel'/'Interne').mkdir(parents=True)
        (root/'Commun').mkdir()
        (root/'Confidentiel'/'secret1.txt').write_text('tulipesecrete123',encoding='utf-8')
        (root/'Confidentiel'/'Interne'/'dossier.txt').write_text('tulipesecrete456',encoding='utf-8')
        (root/'Confidentiel'/'Interne'/'tableau.docx').write_text('test document',encoding='utf-8')
        (root/'Commun'/'public.txt').write_text('hello public',encoding='utf-8')
        cls.app=Application(root,Path(cls.temp.name)/'data','VeryLongAdminPassword123')
        cls.srv=Server(('127.0.0.1',0),cls.app)
        cls.origin='http://127.0.0.1:'+str(cls.srv.server_address[1])
        cls.thread=threading.Thread(target=cls.srv.serve_forever,daemon=True);cls.thread.start()
        cls.app.store.set_metadata('Confidentiel',{'tags':'PriveTag'})
        cls.app.store.index()
        for _ in range(150):
            if not cls.app.store.job['running']:break
            time.sleep(.04)
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown();cls.srv.server_close();cls.temp.cleanup()
    def setUp(self):
        self.admin=self.client('admin','VeryLongAdminPassword123')
        self.call(self.admin,'users',{'action':'create','username':'alice','password':'AliceSecretPassword123'},expected=None,ignore_conflict=True)
        self.call(self.admin,'users',{'action':'create','username':'bruno','password':'BrunoSecretPassword123'},expected=None,ignore_conflict=True)
        self.call(self.admin,'folder-access',{'path':'Confidentiel','restricted':True,'users':['alice']})
        self.alice=self.client('alice','AliceSecretPassword123')
        self.bruno=self.client('bruno','BrunoSecretPassword123')
    def client(self,username,password):
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        result=self.raw(opener,'login',method='POST',data={'username':username,'password':password},csrf=None)
        self.assertEqual(result[0],200,result)
        csrf=self.raw(opener,'bootstrap')[1]['csrf']
        return opener,csrf
    def raw(self,opener,path,method='GET',data=None,csrf=None):
        headers={}
        if method=='POST':
            headers['Origin']=self.origin
            if csrf:headers['X-LibreGED-CSRF']=csrf
            headers['Content-Type']='application/json'
            data=json.dumps(data or {}).encode()
        req=urllib.request.Request(self.origin+'/api/'+path,headers=headers,data=data,method=method)
        try:
            with opener.open(req,timeout=12) as result:
                body=result.read()
                return result.status,json.loads(body) if 'json' in result.headers.get('Content-Type','') else body
        except urllib.error.HTTPError as exc:
            try:body=json.loads(exc.read())
            except Exception:body={}
            return exc.code,body
    def call(self,account,path,data=None,expected=200,ignore_conflict=False):
        opener,csrf=account
        status,body=self.raw(opener,path,method='POST' if data is not None else 'GET',data=data,csrf=csrf)
        if ignore_conflict and status==409:return body
        if expected is not None:self.assertEqual(status,expected,(path,body))
        return body

    def test_01_admin_and_reader_roles(self):
        self.assertTrue(self.call(self.admin,'bootstrap')['user']['admin'])
        self.assertFalse(self.call(self.alice,'bootstrap')['user']['admin'])
        self.assertEqual(self.call(self.alice,'bootstrap')['root'],'Bibliothèque partagée')
        self.assertEqual(self.call(self.bruno,'users',expected=403)['error'],'Réservé à l’administrateur')
    def test_02_private_folder_not_leaked(self):
        names=[x['name'] for x in self.call(self.bruno,'list')['items']]
        self.assertEqual(names,['Commun'])
        self.assertEqual(self.call(self.bruno,'list?path=Confidentiel',expected=403)['error'],'Accès interdit à ce dossier')
        self.assertEqual(self.call(self.bruno,'meta?path=Confidentiel%2Fsecret1.txt',expected=403)['error'],'Accès interdit à ce dossier')
        self.assertEqual(self.call(self.bruno,'preview?path=Confidentiel%2Fsecret1.txt',expected=403)['error'],'Accès interdit à ce dossier')
        self.assertEqual(self.call(self.bruno,'converted?path=Confidentiel%2FInterne%2Ftableau.docx',expected=403)['error'],'Accès interdit à ce dossier')
        opener,csrf=self.bruno
        self.assertEqual(self.raw(opener,'file?path=Confidentiel%2Fsecret1.txt')[0],403)
        self.assertEqual(self.raw(opener,'file?path=Confidentiel%2Fsecret1.txt&download=1')[0],403)
        self.assertEqual(self.raw(opener,'file?path=Confidentiel%2Fsecret1.txt',csrf=csrf)[0],403)
    def test_03_search_tags_no_leak(self):
        self.assertEqual(self.call(self.bruno,'search?q=tulipesecrete123')['items'],[])
        self.assertEqual(self.call(self.bruno,'search?tag=PriveTag')['items'],[])
        self.assertNotIn('PriveTag',self.call(self.bruno,'tags')['tags'])
        self.assertIn('PriveTag',self.call(self.alice,'tags')['tags'])
        self.assertEqual(self.call(self.alice,'search?q=tulipesecrete123')['items'][0]['name'],'secret1.txt')
    def test_04_admin_only_endpoints(self):
        for path in ('logs','stats','job','trash','metadata-export','folder-access?path=Confidentiel'):
            self.call(self.bruno,path,expected=403)
        for path,data in [('mkdir',{'parent':'','name':'x'}),('meta',{'path':'Commun/public.txt','meta':{}}),('delete',{'path':'Commun/public.txt'}),('reindex',{}),('folder-access',{'path':'Commun','restricted':True,'users':[]})]:
            self.call(self.bruno,path,data,expected=403)
        opener,csrf=self.bruno
        self.assertEqual(self.raw(opener,'upload?folder=Commun&name=x.txt',method='POST',data={})[0],403)
    def test_05_inherited_restrictions(self):
        self.call(self.admin,'folder-access',{'path':'Confidentiel/Interne','restricted':True,'users':['bruno']})
        self.call(self.alice,'list?path=Confidentiel/Interne',expected=403)
        self.call(self.bruno,'list?path=Confidentiel/Interne',expected=403)
        self.call(self.admin,'folder-access',{'path':'Confidentiel/Interne','restricted':True,'users':['alice']})
        self.assertIn('dossier.txt',[x['name'] for x in self.call(self.alice,'list?path=Confidentiel/Interne')['items']])
        self.call(self.admin,'folder-access',{'path':'Confidentiel/Interne','restricted':False,'users':[]})
    def test_06_move_and_trash_preserve_acl(self):
        self.call(self.admin,'move',{'source':'Confidentiel','destination':'SecretMove'})
        self.call(self.bruno,'list?path=SecretMove',expected=403)
        self.assertEqual(self.call(self.admin,'folder-access?path=SecretMove')['access']['users'],['alice'])
        self.assertIn('SecretMove',[x['name'] for x in self.call(self.alice,'list')['items']])
        self.assertNotIn('SecretMove',[x['name'] for x in self.call(self.bruno,'list')['items']])
        delete=self.call(self.admin,'delete',{'path':'SecretMove'})
        self.assertNotIn('SecretMove',[x['name'] for x in self.call(self.bruno,'list')['items']])
        self.call(self.admin,'restore',{'id':delete['trash_id']})
        self.call(self.bruno,'list?path=SecretMove',expected=403)
        self.call(self.admin,'move',{'source':'SecretMove','destination':'Confidentiel'})
    def test_07_logout_and_password(self):
        self.call(self.admin,'users',{'action':'password','username':'bruno','password':'NewBrunoPassword456'})
        self.call(self.bruno,'bootstrap',expected=401)
        self.bruno=self.client('bruno','NewBrunoPassword456')
        self.call(self.bruno,'logout',{})
        self.call(self.bruno,'bootstrap',expected=401)
        self.call(self.admin,'users',{'action':'password','username':'bruno','password':'BrunoSecretPassword123'})
    def test_09_file_follows_destination_acl(self):
        self.call(self.admin,'move',{'source':'Commun/public.txt','destination':'Confidentiel/public.txt'})
        self.call(self.bruno,'file?path=Confidentiel%2Fpublic.txt',expected=403)
        self.assertEqual(self.raw(self.alice[0],'file?path=Confidentiel%2Fpublic.txt')[0],200)
        self.call(self.admin,'move',{'source':'Confidentiel/public.txt','destination':'Commun/public.txt'})
        self.assertEqual(self.raw(self.bruno[0],'file?path=Commun%2Fpublic.txt')[0],200)
    def test_10_no_database_inside_documents(self):
        with self.assertRaises(ValueError):
            Application(self.app.store.root,self.app.store.root/'private-data','OtherSecretPassword123')
    def test_08_acl_validation(self):
        self.assertNotEqual(self.call(self.admin,'users',{'action':'create','username':'xx','password':'LongPassphrase01234'},expected=400).get('error'),'')
        self.call(self.admin,'folder-access',{'path':'Confidentiel','restricted':True,'users':['notexistent']},expected=400)
        self.call(self.admin,'folder-access',{'path':'','restricted':True,'users':['alice']},expected=400)
