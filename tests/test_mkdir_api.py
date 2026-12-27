"""Création de dossier : succès, erreurs de permissions et partage en lecture seule."""
import errno
import http.cookiejar
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server

class FolderCreationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        base=Path(cls.tmp.name)
        cls.root=base/'ged';cls.root.mkdir()
        (cls.root/'19-TRESOR_PUBLIC'/'19.2-IMPOTS REVENU').mkdir(parents=True)
        cls.app=Application(cls.root,base/'data')
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
        cls.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        r=cls.opener.open(cls.base+'/api/bootstrap');cls.csrf=json.loads(r.read())['csrf']
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()
    def request(self,name):
        payload=json.dumps({'parent':'19-TRESOR_PUBLIC/19.2-IMPOTS REVENU','name':name}).encode()
        headers={'Origin':self.base,'X-LibreGED-CSRF':self.csrf,'Content-Type':'application/json'}
        request=urllib.request.Request(self.base+'/api/mkdir',data=payload,headers=headers,method='POST')
        try:
            with self.opener.open(request,timeout=10) as res:return res.status,json.loads(res.read())
        except urllib.error.HTTPError as err:return err.code,json.loads(err.read())
    def test_create_folder_in_nested_parent(self):
        code,result=self.request('Dossier-2026')
        self.assertEqual(code,201,result)
        self.assertEqual(result['item']['path'],'19-TRESOR_PUBLIC/19.2-IMPOTS REVENU/Dossier-2026')
        self.assertTrue((self.root/result['item']['path']).is_dir())
    def test_permission_denied_gives_explanation(self):
        with patch.object(self.app.store,'mkdir',side_effect=PermissionError(errno.EACCES,'denied')):
            code,result=self.request('Refuse')
        self.assertEqual(code,403)
        self.assertIn('permissions SMB/ACL',result['error'])
        self.assertFalse((self.root/'19-TRESOR_PUBLIC'/'19.2-IMPOTS REVENU'/'Refuse').exists())
    def test_read_only_storage_gives_explanation(self):
        with patch.object(self.app.store,'mkdir',side_effect=OSError(errno.EROFS,'Read-only file system')):
            code,result=self.request('LectureSeule')
        self.assertEqual(code,403)
        self.assertIn('lecture seule',result['error'])
    def test_existing_folder_not_overwritten(self):
        code,result=self.request('Dossier-2026')
        self.assertEqual(code,409)
        self.assertIn('déjà',result['error'])

if __name__=='__main__':unittest.main()
