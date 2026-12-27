"""API : un compte familial peut déposer sans obtenir les droits administrateur."""
import http.cookiejar
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server
from storage import Store
from access_control import AccessControl
import logging

class ContributorAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)/'library';cls.root.mkdir()
        for dirname in ('Partage','Prive'):(cls.root/dirname).mkdir()
        (cls.root/'Partage'/'existing.txt').write_text('do not replace')
        (cls.root/'Prive'/'secret.txt').write_text('private')
        cls.app=Application(cls.root,Path(cls.temp.name)/'data','AdministratorPhrase456')
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.admin=cls.client('admin','AdministratorPhrase456')
        cls.request(cls.admin,'users',{'action':'create','username':'famille','password':'JeRangeMesDocuments2026!','role':'contributor'},status=201)
        cls.request(cls.admin,'users',{'action':'create','username':'lecteur','password':'PhraseLongueDeLecture!','role':'reader'},status=201)
        cls.request(cls.admin,'folder-access',{'path':'Prive','restricted':True,'users':[]})
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.temp.cleanup()
    @classmethod
    def client(cls,username,password):
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        cls.request((opener,None),'login',{'username':username,'password':password})
        csrf=cls.request((opener,None),'bootstrap')['csrf']
        return opener,csrf
    @classmethod
    def request(cls,session,path,obj=None,status=200,binary=False):
        opener,csrf=session
        headers={}
        if obj is not None or binary:
            headers['Origin']=cls.base
            if csrf:headers['X-LibreGED-CSRF']=csrf
            if binary:
                data=obj
                headers['Content-Type']='application/octet-stream'
            else:
                data=json.dumps(obj).encode('utf-8')
                headers['Content-Type']='application/json'
            method='POST'
        else:data=None;method='GET'
        req=urllib.request.Request(cls.base+'/api/'+path,data=data,headers=headers,method=method)
        try:
            with opener.open(req,timeout=10) as response:
                code=response.status;raw=response.read()
        except urllib.error.HTTPError as exc:
            code=exc.code;raw=exc.read()
        assert code==status,(path,code,status,raw[:256])
        try:return json.loads(raw)
        except (ValueError,UnicodeDecodeError):return raw
    def test_role_created_and_visible(self):
        data=self.request(self.admin,'users')['users']
        self.assertEqual({r['username']:r['role'] for r in data},{'famille':'contributor','lecteur':'reader'})
        family=self.client('famille','JeRangeMesDocuments2026!')
        self.assertEqual(self.request(family,'bootstrap')['user']['role'],'contributor')
    def test_contributor_can_upload_and_make_folders(self):
        family=self.client('famille','JeRangeMesDocuments2026!')
        self.request(family,'mkdir',{'parent':'Partage','name':'Nouveau'},status=201)
        self.assertTrue((self.root/'Partage'/'Nouveau').is_dir())
        payload=b'Bonjour, ceci est un document familial.'
        self.request(family,'upload?'+urllib.parse.urlencode({'folder':'Partage/Nouveau','name':'depot.txt','defer_index':'1'}),payload,status=201,binary=True)
        self.assertEqual((self.root/'Partage'/'Nouveau'/'depot.txt').read_bytes(),payload)
        listing=self.request(family,'list?path=Partage/Nouveau')['items']
        self.assertEqual(listing[0]['name'],'depot.txt')
    def test_reader_cannot_deposit(self):
        reader=self.client('lecteur','PhraseLongueDeLecture!')
        self.request(reader,'mkdir',{'parent':'Partage','name':'PasAutorise'},status=403)
        self.request(reader,'upload?folder=Partage&name=pasautorise.txt',b'non',status=403,binary=True)
        self.assertFalse((self.root/'Partage'/'pasautorise.txt').exists())
    def test_contributor_private_denied_and_no_override(self):
        family=self.client('famille','JeRangeMesDocuments2026!')
        self.request(family,'list?path=Prive',status=403)
        self.request(family,'mkdir',{'parent':'Prive','name':'Fraude'},status=403)
        self.request(family,'upload?folder=Prive&name=fraude.txt',b'data',status=403,binary=True)
        self.assertFalse((self.root/'Prive'/'fraude.txt').exists())
        self.request(family,'upload?folder=Partage&name=existing.txt',b'overwrite',status=409,binary=True)
        self.assertEqual((self.root/'Partage'/'existing.txt').read_text(),'do not replace')
    def test_contributor_cannot_admin(self):
        family=self.client('famille','JeRangeMesDocuments2026!')
        for path,data in (
            ('delete',{'path':'Partage/existing.txt'}),
            ('move',{'source':'Partage/existing.txt','destination':'Partage/vol.txt'}),
            ('meta',{'path':'Partage/existing.txt','meta':{'tags':'hello'}}),
            ('reindex',{}),
            ('users',{'action':'create','username':'intru','password':'UnePhraseBienLongue!','role':'contributor'}),
            ('folder-access',{'path':'Prive','restricted':False,'users':[]}),
            ('users',{'action':'role','username':'famille','role':'admin'}),
        ):self.request(family,path,data,status=403)
        for path in ('users','logs','stats','trash','job','metadata-export'):
            self.request(family,path,status=403)
    def test_role_change_revokes_session(self):
        family=self.client('famille','JeRangeMesDocuments2026!')
        self.request(self.admin,'users',{'action':'role','username':'famille','role':'reader'})
        self.request(family,'bootstrap',status=401)
        restricted=self.client('famille','JeRangeMesDocuments2026!')
        self.request(restricted,'mkdir',{'parent':'Partage','name':'Prohibee'},status=403)
        self.request(self.admin,'users',{'action':'role','username':'famille','role':'contributor'})
    def test_unknown_role_rejected(self):
        self.request(self.admin,'users',{'action':'create','username':'wrongrole','password':'UnePhraseBienLongue!','role':'admin'},status=400)
        self.request(self.admin,'users',{'action':'role','username':'famille','role':'admin'},status=400)
    def test_migration_defaults_existing_users_to_reader(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'doc';root.mkdir()
            store=Store(root,Path(directory)/'data',logging.getLogger('test'))
            with store._connect() as db:
                db.execute('CREATE TABLE access_users (username TEXT PRIMARY KEY, salt TEXT NOT NULL, digest TEXT NOT NULL, iterations INTEGER NOT NULL, created_at INTEGER NOT NULL)')
                db.execute('INSERT INTO access_users VALUES (?,?,?,?,?)',('existant','salt','digest',500000,1))
            acl=AccessControl(store,logging.getLogger('test'))
            self.assertEqual(acl.users()[0]['role'],'reader')

if __name__=='__main__':unittest.main()
