"""Profil local, avatars, droits des comptes et sécurité, sans SMTP."""
import base64
import http.cookiejar
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server

PNG='data:image/png;base64,'+base64.b64encode(
    b'\x89PNG\r\n\x1a\n'+b'\x00\x00\x00\rIHDR'+
    b'\x00\x00\x00\x01\x00\x00\x00\x01'+b'\x08\x06\x00\x00\x00'+
    b'\x1f\x15\xc4\x89'+b'\x00\x00\x00\x00IEND\xaeB\x60\x82'
).decode('ascii')

class AccountProfilesHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        root=Path(cls.tmp.name)/'documents';root.mkdir()
        (root/'Secret').mkdir()
        cls.app=Application(root,Path(cls.tmp.name)/'data','AdministratorTestPassword!123')
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.origin='http://127.0.0.1:'+str(cls.server.server_address[1])
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.app.access.create_user('alice','AliceTestPassword!123','contributor')
        cls.app.access.create_user('bob','BobTestPassword!123','reader')
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()

    def request(self,client,path,payload=None,csrf=None):
        method='POST' if payload is not None else 'GET'
        headers={}
        if payload is not None:
            headers={'Content-Type':'application/json','Origin':self.origin}
            if csrf:headers['X-LibreGED-CSRF']=csrf
        request=urllib.request.Request(self.origin+'/api/'+path,method=method,headers=headers,
            data=json.dumps(payload).encode('utf-8') if payload is not None else None)
        try:
            with client.open(request,timeout=12) as res:
                body=res.read();ctype=res.headers.get('Content-Type','')
                return res.status,json.loads(body) if 'json' in ctype else body
        except urllib.error.HTTPError as error:
            body=error.read()
            try:return error.code,json.loads(body)
            except ValueError:return error.code,body

    def client(self,username,password):
        client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status,body=self.request(client,'login',{'username':username,'password':password})
        self.assertEqual(status,200,body)
        status,body=self.request(client,'bootstrap');self.assertEqual(status,200,body)
        return client,body['csrf']

    def admin(self):return self.client('admin','AdministratorTestPassword!123')

    def test_profile_self_service_and_private_avatar(self):
        alice,token=self.client('alice','AliceTestPassword!123')
        bob,_=self.client('bob','BobTestPassword!123')
        status,body=self.request(alice,'profile',{'action':'profile','profile':{
            'display_name':'Alice Maison','avatar_style':'photo','avatar_color':'plum',
            'avatar_symbol':'🦊','avatar_data':PNG}},csrf=token)
        self.assertEqual(status,200,body)
        self.assertEqual(body['profile']['display_name'],'Alice Maison')
        self.assertTrue(body['profile']['has_photo'])
        status,blob=self.request(alice,'avatar?username=alice')
        self.assertEqual(status,200);self.assertEqual(blob[:8],b'\x89PNG\r\n\x1a\n')
        self.assertEqual(self.request(bob,'avatar?username=alice')[0],403)
        admin,_=self.admin();self.assertEqual(self.request(admin,'avatar?username=alice')[0],200)
        status,body=self.request(alice,'profile',{'action':'profile','profile':{
            'avatar_style':'symbol','avatar_symbol':'🐱'}},csrf=token)
        self.assertEqual(status,200,body)
        self.assertFalse(body['profile']['has_photo'])
        self.assertEqual(self.request(alice,'avatar?username=alice')[0],404)

    def test_invalid_images_and_csrf(self):
        alice,csrf=self.client('alice','AliceTestPassword!123')
        for picture in ('data:image/svg+xml;base64,PHN2Zz4=',
                        'data:image/png;base64,QQ==',
                        'data:image/png;base64,!!!'):
            status,body=self.request(alice,'profile',{'action':'profile','profile':{
                'avatar_style':'photo','avatar_data':picture}},csrf=csrf)
            self.assertEqual(status,400,body)
        status,_=self.request(alice,'profile',{'action':'profile','profile':{'display_name':'No token'}})
        self.assertEqual(status,403)
        self.assertEqual(self.request(alice,'users')[0],403)
        self.assertEqual(self.request(alice,'users',{'action':'enabled','username':'bob','enabled':False},csrf=csrf)[0],403)

    def test_admin_changes_status_and_revokes_sessions(self):
        admin,adm_csrf=self.admin();alice,alice_csrf=self.client('alice','AliceTestPassword!123')
        status,_=self.request(admin,'users',{'action':'enabled','username':'alice','enabled':False},csrf=adm_csrf)
        self.assertEqual(status,200)
        self.assertEqual(self.request(alice,'bootstrap')[0],401)
        new_client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(new_client,'login',{'username':'alice','password':'AliceTestPassword!123'})[0],401)
        self.assertEqual(self.request(admin,'users',{'action':'enabled','username':'alice','enabled':True},csrf=adm_csrf)[0],200)
        self.assertEqual(self.request(new_client,'login',{'username':'alice','password':'AliceTestPassword!123'})[0],200)
        self.assertEqual(self.request(admin,'users',{'action':'role','username':'alice','role':'reader'},csrf=adm_csrf)[0],200)
        self.assertEqual(self.request(new_client,'bootstrap')[0],401)
        self.assertEqual(self.request(admin,'users',{'action':'role','username':'alice','role':'contributor'},csrf=adm_csrf)[0],200)

    def test_local_password_recovery_and_lockout(self):
        admin,adm_csrf=self.admin();bob,csrf=self.client('bob','BobTestPassword!123')
        self.assertEqual(self.request(bob,'profile',{'action':'password','old_password':'BAD','new_password':'AnotherPassword!123'},csrf=csrf)[0],403)
        self.assertEqual(self.request(bob,'profile',{'action':'password','old_password':'BobTestPassword!123','new_password':'AnotherPassword!123'},csrf=csrf)[0],200)
        self.assertEqual(self.request(bob,'bootstrap')[0],401)
        self.assertEqual(self.request(admin,'users',{'action':'password','username':'bob','password':'BobTestPassword!123'},csrf=adm_csrf)[0],200)
        self.app.throttle.entries.clear()
        unknown=urllib.request.build_opener()
        for _ in range(5):self.assertEqual(self.request(unknown,'login',{'username':'bob','password':'incorrect'})[0],401)
        self.assertEqual(self.request(unknown,'login',{'username':'bob','password':'BobTestPassword!123'})[0],401)
        self.assertGreater(self.app.access.profile_for('bob')['locked_until'],0)
        self.assertEqual(self.request(admin,'users',{'action':'unlock','username':'bob'},csrf=adm_csrf)[0],200)
        self.assertEqual(self.request(unknown,'login',{'username':'bob','password':'BobTestPassword!123'})[0],200)

    def test_admin_rename_preserves_acl_and_trash_rules(self):
        admin,token=self.admin()
        self.app.access.set_folder_access('Secret',True,['alice'])
        self.app.access.store_deleted_path('test-trash-147','Secret')
        status,body=self.request(admin,'users',{'action':'rename','username':'alice','new_username':'alice2'},csrf=token)
        self.assertEqual(status,200,body)
        self.assertEqual(body['username'],'alice2')
        with self.app.store._connect() as db:
            row=db.execute('SELECT rules_json FROM access_deleted WHERE trash_id=?',('test-trash-147',)).fetchone()
            self.assertIn('alice2',row['rules_json']);self.assertNotIn('"alice"',row['rules_json'])
        self.app.access.restore_deleted_path('test-trash-147')
        self.assertEqual(self.app.access.folder_access('Secret')['users'],['alice2'])
        self.assertEqual(self.request(admin,'users',{'action':'rename','username':'alice2','new_username':'alice'},csrf=token)[0],200)
        self.assertEqual(self.app.access.folder_access('Secret')['users'],['alice'])

    def test_admin_password_stays_external(self):
        admin,csrf=self.admin()
        status,body=self.request(admin,'profile')
        self.assertEqual(status,200);self.assertTrue(body['admin_password_external'])
        status,body=self.request(admin,'profile',{'action':'password','old_password':'AdministratorTestPassword!123','new_password':'AnotherAdminPassword!123'},csrf=csrf)
        self.assertEqual(status,403)
        self.assertIn('LIBREGED_PASSWORD',body['error'])

if __name__=='__main__':unittest.main()
