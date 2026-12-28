"""Cas de régression : personnalisation des dossiers sans perte de données."""
import json
import logging
from pathlib import Path
import tempfile
import unittest
import http.cookiejar
import threading
import urllib.request
import urllib.error
from server import Application, Server

class FolderColorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'docs';self.root.mkdir()
        self.data=Path(self.tmp.name)/'data'
        (self.root/'Projets').mkdir();(self.root/'Projets'/'Travaux').mkdir()
        (self.root/'Projets'/'Travaux'/'note.txt').write_text('Contenu du document',encoding='utf-8')
        self.app=Application(self.root,self.data)
        self.http=Server(('127.0.0.1',0),self.app)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.base=f'http://127.0.0.1:{self.http.server_address[1]}'
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=self.call('bootstrap')['csrf']
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.tmp.cleanup()
    def call(self,endpoint,body=None):
        headers={'Origin':self.base,'X-LibreGED-CSRF':getattr(self,'csrf','')} if body is not None else {}
        data=json.dumps(body).encode() if body is not None else None
        if body is not None:headers['Content-Type']='application/json'
        req=urllib.request.Request(self.base+'/api/'+endpoint,data=data,headers=headers,method='POST' if body is not None else 'GET')
        try:
            with self.opener.open(req,timeout=15) as r:return json.load(r)
        except urllib.error.HTTPError as e:return {'status':e.code,'error':json.load(e).get('error','')}
    def test_palette_and_security(self):
        self.assertEqual(self.call('bootstrap')['version'],'0.8.0-alpha4')
        item=self.call('folder-color',{'path':'Projets','color':'blue'})['item']
        self.assertEqual(item['color'],'blue')
        self.assertEqual(self.call('list')['items'][0]['color'],'blue')
        self.assertEqual(self.call('folder-color',{'path':'Projets','color':'<script>'})['status'],400)
        self.assertEqual(self.call('folder-color',{'path':'','color':'green'})['status'],400)
        self.assertEqual(self.call('folder-color',{'path':'Projets/Travaux/note.txt','color':'green'})['status'],400)
        self.assertEqual(self.call('folder-color',{'path':'../outside','color':'green'})['status'],400)
        self.assertEqual(self.call('folder-color',{'path':'Projets','color':'default'})['item']['color'],'default')
        self.assertEqual(self.call('list')['items'][0]['color'],'default')
    def test_move_delete_restore_recursive(self):
        self.call('folder-color',{'path':'Projets','color':'green'})
        self.call('folder-color',{'path':'Projets/Travaux','color':'purple'})
        self.assertIn('item',self.call('move',{'source':'Projets','destination':'Projets2'}))
        self.assertEqual(self.call('list')['items'][0]['color'],'green')
        self.assertEqual(self.call('list?path=Projets2')['items'][0]['color'],'purple')
        trashed=self.call('delete',{'path':'Projets2'})
        self.assertTrue(trashed['ok'])
        self.assertEqual(self.call('list')['items'],[])
        self.assertIn('item',self.call('restore',{'id':trashed['trash_id']}))
        self.assertTrue((self.root/'Projets2'/'Travaux'/'note.txt').is_file())
        self.assertEqual(self.call('list')['items'][0]['color'],'green')
        self.assertEqual(self.call('list?path=Projets2')['items'][0]['color'],'purple')

    def test_custom_hex_strict_validation_and_normalization(self):
        item=self.call('folder-color',{'path':'Projets','color':'#A1b2C3'})['item']
        self.assertEqual(item['color'],'#a1b2c3')
        self.assertEqual(self.call('list')['items'][0]['color'],'#a1b2c3')
        for invalid in ('#abc','#12345678','#a1b2cg','red','var(--accent)',
                        'rgb(0,0,0)',' #112233','#112233 ', '#112233;display:none',
                        '#112233\n',None,42):
            with self.subTest(color=invalid):
                self.assertEqual(self.call('folder-color',{'path':'Projets','color':invalid})['status'],400)
                self.assertEqual(self.call('list')['items'][0]['color'],'#a1b2c3')
        self.assertEqual(self.call('folder-color',{'path':'Projets','color':'default'})['item']['color'],'default')
        self.assertEqual(self.call('list')['items'][0]['color'],'default')

    def test_custom_hex_survives_move_trash_restore_and_index(self):
        self.call('folder-color',{'path':'Projets','color':'#010203'})
        self.call('folder-color',{'path':'Projets/Travaux','color':'#Ff9900'})
        self.assertIn('item',self.call('move',{'source':'Projets','destination':'Archives'}))
        self.assertEqual(self.call('list')['items'][0]['color'],'#010203')
        self.assertEqual(self.call('list?path=Archives')['items'][0]['color'],'#ff9900')
        deleted=self.call('delete',{'path':'Archives'})
        self.assertTrue(deleted['ok'])
        self.assertIn('item',self.call('restore',{'id':deleted['trash_id']}))
        self.assertEqual(self.call('list')['items'][0]['color'],'#010203')
        self.assertEqual(self.call('list?path=Archives')['items'][0]['color'],'#ff9900')
        self.app.store.index()
        for _ in range(300):
            if not self.app.store.job['running']:break
            threading.Event().wait(.02)
        self.assertEqual(self.call('list')['items'][0]['color'],'#010203')
        self.assertEqual(self.call('list?path=Archives')['items'][0]['color'],'#ff9900')

if __name__=='__main__':unittest.main()
