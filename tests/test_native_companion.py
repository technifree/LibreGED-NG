"""Ouverture native : tickets éphémères, droits, versions et conflits."""
import http.cookiejar
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Application,Server,NATIVE_OPEN_EXTS
from companion.companion import (
    CompanionError, parse_protocol_uri, validate_server_origin, _safe_filename,
    check_server, _json_request, _download_document, _commit_file,
    ALLOWED_EXTENSIONS, _mark_macro_file_as_downloaded
)


class NativeCompanionAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        base=Path(cls.tmp.name)
        cls.root=base/'documents';cls.root.mkdir()
        (cls.root/'Partage').mkdir()
        (cls.root/'Prive').mkdir()
        (cls.root/'Partage'/'rapport.txt').write_text('Version initiale indexable',encoding='utf-8')
        (cls.root/'Partage'/'budget.xlsm').write_bytes(b'PK\x03\x04macro-enabled-workbook')
        (cls.root/'Prive'/'secret.pdf').write_bytes(b'%PDF-1.4 secret')
        cls.app=Application(cls.root,base/'data','AdminPasswordForTests123!')
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.admin=cls.client('admin','AdminPasswordForTests123!')
        cls.call(cls.admin,'users',{'action':'create','username':'reader','password':'ReaderPasswordForTests123!'},status=201)
        cls.call(cls.admin,'folder-access',{'path':'Prive','restricted':True,'users':[]})
        cls.call(cls.admin,'folder-access',{'path':'Partage','restricted':True,'users':['reader']})
        cls.reader=cls.client('reader','ReaderPasswordForTests123!')
        # Les sessions de test sont déjà créées ; le transport devient local autonome.
        cls.app.network=False
        cls.app.store.set_metadata('Partage/rapport.txt',{'author':'Auteur','tags':'Famille, GED','comment':'Commentaire conservé','version':'A'})
        cls.app.store.index_file('Partage/rapport.txt')

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()

    @classmethod
    def client(cls,username,password):
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        req=urllib.request.Request(
            cls.base+'/api/login',
            data=json.dumps({'username':username,'password':password}).encode(),
            headers={'Content-Type':'application/json'},
            method='POST'
        )
        with opener.open(req,timeout=10) as response:
            json.loads(response.read())
        with opener.open(cls.base+'/api/bootstrap',timeout=10) as response:
            csrf=json.loads(response.read())['csrf']
        return opener,csrf

    @classmethod
    def raw(cls,opener,path,method='GET',data=None,csrf=None,binary=False,headers=None):
        head=dict(headers or {})
        body=None
        if data is not None or binary:
            body=data if binary else json.dumps(data).encode()
            if binary:
                head.setdefault('Content-Type','application/octet-stream')
            else:
                head.setdefault('Content-Type','application/json')
            if csrf:
                head['Origin']=cls.base
                head['X-LibreGED-CSRF']=csrf
        req=urllib.request.Request(cls.base+'/api/'+path,data=body,headers=head,method=method)
        try:
            with opener.open(req,timeout=15) as response:
                raw=response.read()
                ctype=response.headers.get('Content-Type','')
                return response.status,(json.loads(raw) if 'json' in ctype else raw),response.headers
        except urllib.error.HTTPError as exc:
            raw=exc.read()
            try:data=json.loads(raw)
            except Exception:data={}
            return exc.code,data,exc.headers

    @classmethod
    def call(cls,session,path,data=None,status=200,method=None,headers=None,binary=False):
        opener,csrf=session
        verb=method or ('POST' if data is not None or binary else 'GET')
        code,result,_=cls.raw(opener,path,verb,data,csrf if verb=='POST' and path not in ('login',) else None,binary,headers)
        assert code==status,(path,code,status,result)
        return result

    def issue(self,session,path='Partage/rapport.txt',mode='copy'):
        return self.call(session,'native/ticket',{'path':path,'mode':mode},status=200)

    def claim(self,uri):
        query=urllib.parse.urlsplit(uri).query
        ticket=urllib.parse.parse_qs(query)['ticket'][0]
        opener=urllib.request.build_opener()
        code,result,_=self.raw(opener,'native/claim','POST',{'ticket':ticket})
        return code,result

    def download(self,claim):
        opener=urllib.request.build_opener()
        code,result,_=self.raw(opener,'native/download','POST',{'download_token':claim['download_token']})
        return code,result

    def test_00_local_launch_requires_explicit_enablement(self):
        from unittest.mock import patch, MagicMock
        payload={'path':'Partage/rapport.txt','mode':'copy','launch_local':True}
        self.call(self.admin,'native/ticket',payload,status=403)
        self.app.native_local_launch=True
        try:
            with patch('server.subprocess.Popen') as popen:
                proc=MagicMock();popen.return_value=proc
                result=self.call(self.admin,'native/ticket',payload)
                self.assertTrue(result['launched'])
                self.assertNotIn('uri',result)
                args=popen.call_args.args[0]
                self.assertEqual(args[-1],'--stdin-ticket')
                uri=proc.stdin.write.call_args.args[0].decode()
                self.assertTrue(uri.startswith('libreged://open?'))
                code,claim=self.claim(uri)
                self.assertEqual(code,200)
                self.assertEqual(claim['mode'],'copy')
                self.assertEqual(self.download(claim)[0],200)
            with patch('server.subprocess.Popen',side_effect=OSError('test')):
                self.call(self.admin,'native/ticket',payload,status=503)
        finally:
            self.app.native_local_launch=False

    def test_01_health_is_public_but_does_not_expose_documents(self):
        code,data,_=self.raw(urllib.request.build_opener(),'native/health')
        self.assertEqual(code,200)
        self.assertEqual(data,{'app':'LibreGED NG','version':'0.7.0-alpha3','native_protocol':1})

    def test_02_companion_package_is_downloadable_after_authentication(self):
        code,content,headers=self.raw(self.admin[0],'native/companion-package')
        self.assertEqual(code,200)
        self.assertEqual(headers.get('Content-Type'),'application/zip')
        self.assertTrue(content.startswith(b'PK'))
        self.assertIn(b'companion.py',content)

    def test_02b_xlsm_is_allowed_by_server_and_companion(self):
        self.assertIn('.xlsm',NATIVE_OPEN_EXTS)
        self.assertIn('.xlsm',ALLOWED_EXTENSIONS)
        self.assertEqual(_safe_filename('budget.xlsm'),'budget.xlsm')
        ticket=self.issue(self.admin,'Partage/budget.xlsm','copy')
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200,claim)
        code,content=self.download(claim)
        self.assertEqual(code,200)
        self.assertEqual(content,b'PK\x03\x04macro-enabled-workbook')

    def test_02c_windows_macro_download_receives_zone_identifier(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'budget.xlsm'
            path.write_bytes(b'workbook')
            with patch('companion.companion.sys.platform','win32'):
                _mark_macro_file_as_downloaded(path,'https://ged.example')
            marker=Path(str(path)+':Zone.Identifier')
            self.assertIn('ZoneId=3',marker.read_text(encoding='utf-8'))
            self.assertIn('https://ged.example',marker.read_text(encoding='utf-8'))

    def test_03_copy_ticket_is_single_use_and_download_is_single_use(self):
        ticket=self.issue(self.admin)
        self.assertIn('libreged://open?',ticket['uri'])
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200,claim)
        self.assertEqual(claim['mode'],'copy')
        self.assertIsNone(claim['write_token'])
        code,content=self.download(claim)
        self.assertEqual(code,200)
        self.assertEqual(content,b'Version initiale indexable')
        code,again=self.download(claim)
        self.assertEqual(code,410)
        self.assertIn('déjà utilisée',again['error'])

    def test_04_reader_can_copy_but_cannot_request_edit(self):
        copy=self.issue(self.reader)
        self.assertIn('libreged://open?',copy['uri'])
        code,result,_=self.raw(self.reader[0],'native/ticket','POST',{'path':'Partage/rapport.txt','mode':'edit'},self.reader[1])
        self.assertEqual(code,403)
        self.assertIn('administrateur',result['error'])

    def test_05_restricted_folder_is_checked_again_at_claim(self):
        # Reader has access to Partage but not Prive.
        code,result,_=self.raw(self.reader[0],'native/ticket','POST',{'path':'Prive/secret.pdf','mode':'copy'},self.reader[1])
        self.assertEqual(code,403)
        self.assertIn('Accès interdit',result['error'])

    def test_06_edit_commit_saves_previous_version_and_preserves_metadata(self):
        ticket=self.issue(self.admin,mode='edit')
        origin=urllib.parse.urlsplit(ticket['uri'])
        server_url=urllib.parse.parse_qs(origin.query)['server'][0]
        native_ticket=urllib.parse.parse_qs(origin.query)['ticket'][0]
        health=check_server(server_url)
        self.assertEqual(health['app'],'LibreGED NG')
        claim=_json_request(server_url,'/api/native/claim',{'ticket':native_ticket})
        self.assertTrue(claim['write_token'])
        with tempfile.TemporaryDirectory() as local:
            local_file=Path(local)/claim['filename']
            _download_document(server_url,claim,local_file)
            self.assertEqual(local_file.read_bytes(),b'Version initiale indexable')
            local_file.write_bytes(b'Version modifiee avec le compagnon')
            result=_commit_file(server_url,claim['write_token'],local_file)
        self.assertTrue(result['ok'])
        self.assertTrue(result['changed'])
        self.assertTrue(result['previous_version_saved'])
        self.assertEqual(result['indexing'],'updated')
        self.assertEqual((self.root/'Partage'/'rapport.txt').read_bytes(),b'Version modifiee avec le compagnon')
        meta=self.app.store.metadata('Partage/rapport.txt')
        self.assertEqual(meta['author'],'Auteur')
        self.assertEqual(meta['tags'],'Famille, GED')
        self.assertEqual(meta['comment'],'Commentaire conservé')
        hits=self.app.store.search('modifiee')
        self.assertTrue(any(hit.get('path')=='Partage/rapport.txt' for hit in hits))
        versions=self.call(self.admin,'native/versions?path=Partage%2Frapport.txt')['items']
        self.assertEqual(len(versions),1)
        self.assertEqual(versions[0]['size'],len(b'Version initiale indexable'))
        self.assertTrue(result['write_token'])

    def test_07_conflict_does_not_overwrite_server_copy(self):
        ticket=self.issue(self.admin,mode='edit')
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200)
        self.download(claim)
        (self.root/'Partage'/'rapport.txt').write_text('Modification concurrente',encoding='utf-8')
        code,result,_=self.raw(
            urllib.request.build_opener(),'native/commit','POST',
            b'Modification locale',
            headers={'X-LibreGED-Native-Write':claim['write_token']},
            binary=True
        )
        self.assertEqual(code,409)
        self.assertIn('modifié depuis son ouverture',result['error'])
        self.assertEqual((self.root/'Partage'/'rapport.txt').read_text(encoding='utf-8'),'Modification concurrente')

    def test_08_previous_version_can_be_restored(self):
        (self.root/'Partage'/'rapport.txt').write_bytes(b'Version initiale indexable')
        ticket=self.issue(self.admin,mode='edit')
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200)
        code,result,_=self.raw(
            urllib.request.build_opener(),'native/commit','POST',
            b'Nouvelle version',
            headers={'X-LibreGED-Native-Write':claim['write_token']},
            binary=True
        )
        self.assertEqual(code,200,result)
        history=self.call(self.admin,'native/versions?path=Partage%2Frapport.txt')
        versions=history['items']
        version_id=versions[0]['id']
        restored=self.call(self.admin,'native/restore',{'path':'Partage/rapport.txt','id':version_id,'current_sha256':history['current_sha256']})
        self.assertTrue(restored['ok'])
        self.assertEqual(restored['indexing'],'updated')
        self.assertEqual((self.root/'Partage'/'rapport.txt').read_bytes(),b'Version initiale indexable')
        versions_after=self.call(self.admin,'native/versions?path=Partage%2Frapport.txt')['items']
        self.assertGreaterEqual(len(versions_after),2)

    def test_09_version_history_follows_a_document_move(self):
        (self.root/'Partage'/'rapport.txt').write_bytes(b'Avant deplacer')
        ticket=self.issue(self.admin,mode='edit')
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200)
        code,result,_=self.raw(
            urllib.request.build_opener(),'native/commit','POST',
            b'Apres modification avant deplacer',
            headers={'X-LibreGED-Native-Write':claim['write_token']},
            binary=True
        )
        self.assertEqual(code,200,result)
        before=self.call(self.admin,'native/versions?path=Partage%2Frapport.txt')
        self.call(self.admin,'move',{'source':'Partage/rapport.txt','destination':'Partage/rapport-deplace.txt'})
        history=self.call(self.admin,'native/versions?path=Partage%2Frapport-deplace.txt')
        self.assertEqual(len(history['items']),len(before['items']))
        self.assertTrue(any(item['size']==len(b'Avant deplacer') for item in history['items']))

    def test_10_restore_rejects_stale_history_without_overwrite(self):
        (self.root/'Partage'/'rapport.txt').write_bytes(b'Version initiale indexable')
        ticket=self.issue(self.admin,mode='edit')
        code,claim=self.claim(ticket['uri'])
        self.assertEqual(code,200)
        code,result,_=self.raw(
            urllib.request.build_opener(),'native/commit','POST',
            b'Nouvelle version pour historique',
            headers={'X-LibreGED-Native-Write':claim['write_token']},
            binary=True
        )
        self.assertEqual(code,200,result)
        history=self.call(self.admin,'native/versions?path=Partage%2Frapport.txt')
        (self.root/'Partage'/'rapport.txt').write_bytes(b'Modification externe concurrente')
        code,result,_=self.raw(
            self.admin[0],'native/restore','POST',
            {'path':'Partage/rapport.txt','id':history['items'][0]['id'],'current_sha256':history['current_sha256']},
            self.admin[1]
        )
        self.assertEqual(code,409)
        self.assertIn('changé depuis',result['error'])
        self.assertEqual((self.root/'Partage'/'rapport.txt').read_bytes(),b'Modification externe concurrente')

    def test_11_logout_invalidates_unclaimed_ticket(self):
        token,csrf=self.app.create_session('admin')
        cookie='libreged_sid='+token
        opener=urllib.request.build_opener()
        headers={'Cookie':cookie,'Origin':self.base,'X-LibreGED-CSRF':csrf,'Content-Type':'application/json'}
        req=urllib.request.Request(
            self.base+'/api/native/ticket',
            data=json.dumps({'path':'Partage/rapport.txt','mode':'copy'}).encode(),
            headers=headers,method='POST'
        )
        with opener.open(req,timeout=10) as response:
            ticket=json.loads(response.read())
        self.app.remove_session(cookie)
        code,result=self.claim(ticket['uri'])
        self.assertEqual(code,401)
        self.assertIn('session',result['error'].lower())

    def test_12_native_open_extension_allowlist(self):
        (self.root/'Partage'/'script.py').write_text('print("no")')
        code,result,_=self.raw(self.admin[0],'native/ticket','POST',{'path':'Partage/script.py','mode':'copy'},self.admin[1])
        self.assertEqual(code,415)

    def test_13_remote_http_is_rejected(self):
        self.app.network=True
        self.app.secure=False
        code,result,_=self.raw(self.admin[0],'native/ticket','POST',{'path':'Partage/rapport.txt','mode':'copy'},self.admin[1])
        self.assertEqual(code,403)
        self.assertIn('HTTPS',result['error'])
        self.app.network=False


class CompanionProtocolTests(unittest.TestCase):
    def test_local_cli_reads_ticket_from_standard_input(self):
        import io
        from unittest.mock import patch
        from companion import companion
        uri='libreged://open?server=http%3A%2F%2F127.0.0.1%3A8765&ticket='+'A'*43
        with patch.object(sys,'stdin',io.StringIO(uri)), patch.object(companion,'run_gui',return_value=0) as gui:
            self.assertEqual(companion.main(['--stdin-ticket']),0)
            gui.assert_called_once_with(uri, integrated=True)
        with patch.object(sys,'stdin',io.StringIO('x'*8193)), patch.object(companion,'run_gui') as gui:
            self.assertEqual(companion.main(['--stdin-ticket']),2)
            gui.assert_not_called()

    def test_protocol_uri_accepts_only_ticket_and_server(self):
        import urllib.parse
        ticket='A'*43
        server='https://ged.example.test:8765'
        uri='libreged://open?'+urllib.parse.urlencode({'server':server,'ticket':ticket})
        self.assertEqual(parse_protocol_uri(uri),(server,ticket))

    def test_rejects_wrong_protocol_extra_fields_and_bad_ticket(self):
        for uri in (
            'https://example.test/?ticket='+'A'*43,
            'libreged://open?server=https%3A%2F%2Fexample.test&ticket=short',
            'libreged://open?server=https%3A%2F%2Fexample.test&ticket='+'A'*43+'&path=%2Fetc%2Fpasswd',
        ):
            with self.assertRaises(CompanionError):
                parse_protocol_uri(uri)

    def test_remote_http_and_server_path_are_rejected(self):
        with self.assertRaises(CompanionError):
            validate_server_origin('http://192.168.1.35:8765')
        with self.assertRaises(CompanionError):
            validate_server_origin('https://ged.example.test/subpath')
        with self.assertRaises(CompanionError):
            validate_server_origin('https://user:pass@ged.example.test')

    def test_local_http_is_allowed_only_for_loopback(self):
        self.assertEqual(validate_server_origin('http://127.0.0.1:8765'),'http://127.0.0.1:8765')
        self.assertEqual(validate_server_origin('http://localhost:8765'),'http://localhost:8765')

    def test_filename_is_sanitized_and_active_types_are_blocked(self):
        self.assertEqual(_safe_filename('../../facture.pdf'),'facture.pdf')
        for name in ('script.py','application.exe','page.html','macro.docm','../'):
            with self.assertRaises(CompanionError):
                _safe_filename(name)


if __name__=='__main__':
    unittest.main()
