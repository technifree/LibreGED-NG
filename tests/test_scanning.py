"""Tests du scan: autorisations, accès NAS, anti-écrasement, backend SANE."""
import http.cookiejar
import json
import logging
from pathlib import Path
from unittest.mock import patch
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Application, Server
import scanner_support

class ScannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)/'GED'
        cls.root.mkdir()
        (cls.root/'Public').mkdir()
        (cls.root/'Prive').mkdir()
        cls.app=Application(cls.root,Path(cls.temp.name)/'data','AdminPasswordLong2026')
        cls.server=Server(('127.0.0.1',0),cls.app)
        cls.base='http://127.0.0.1:'+str(cls.server.server_address[1])
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.admin=cls.login('admin','AdminPasswordLong2026')
        cls.request(cls.admin,'users',{'action':'create','username':'famille','password':'SecureFamilyPhrase2026','role':'contributor'},201)
        cls.request(cls.admin,'users',{'action':'create','username':'lecteur','password':'SecureReaderPhrase2026','role':'reader'},201)
        cls.request(cls.admin,'folder-access',{'path':'Prive','restricted':True,'users':[]})
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()
    @classmethod
    def request(cls,session,endpoint,body=None,status=200):
        opener,csrf=session
        data=json.dumps(body).encode('utf-8') if body is not None else None
        headers={'Origin':cls.base,'X-LibreGED-CSRF':csrf,'Content-Type':'application/json'} if data else {}
        req=urllib.request.Request(cls.base+'/api/'+endpoint,data=data,headers=headers,method='POST' if data else 'GET')
        try:
            with opener.open(req,timeout=10) as resp:
                actual=resp.status;result=resp.read()
        except urllib.error.HTTPError as exc:
            actual=exc.code;result=exc.read()
        assert actual==status,(endpoint,actual,status,result)
        return json.loads(result)
    @classmethod
    def login(cls,username,password):
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        cls.request((opener,''),'login',{'username':username,'password':password})
        bootstrap=cls.request((opener,''),'bootstrap')
        return (opener,bootstrap['csrf'])
    @staticmethod
    def mock_scan(_device,image,pdf,resolution, **kwargs):
        Path(pdf).write_bytes(b'%PDF-1.4\nSimulation scanner\n')
        return Path(pdf)
    def test_reader_cannot_list_or_scan(self):
        reader=self.login('lecteur','SecureReaderPhrase2026')
        self.request(reader,'scanners?folder=Public',status=403)
        self.request(reader,'scan',{'folder':'Public','device':'test:sane','name':'lecture'},403)
    def test_contributor_cannot_scan_private(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        with patch('server.acquire_scan',side_effect=self.mock_scan) as acquire:
            self.request(family,'scanners?folder=Prive',status=403)
            self.request(family,'scan',{'folder':'Prive','device':'test:sane','name':'secret'},403)
            acquire.assert_not_called()
    def test_contributor_scans_without_overwriting_existing(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        with patch('server.acquire_scan',side_effect=self.mock_scan):
            info=self.request(family,'scan',{'folder':'Public','device':'test:sane','name':'Document2026','resolution':300},201)
            self.assertEqual(info['item']['name'],'Document2026.pdf')
            created=self.root/'Public'/'Document2026.pdf'
            self.assertTrue(created.is_file())
            original=created.read_bytes()
            self.request(family,'scan',{'folder':'Public','device':'test:sane','name':'Document2026'},409)
            self.assertEqual(created.read_bytes(),original)
            self.request(family,'scan',{'folder':'Public','device':'test:sane','name':'../evil'},400)
            self.assertFalse((self.root/'evil.pdf').exists())
    def test_invalid_resolution(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        self.request(family,'scan',{'folder':'Public','device':'test:sane','resolution':1200},400)

    def test_invalid_pages_and_scan_options(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        for pages in (-1,0,21,1.5,'20',True):
            self.request(family,'scan',{'folder':'Public','device':'test:sane','pages':pages},400)
        self.request(family,'scan',{'folder':'Public','device':'test:sane','pages':2,'source':'flatbed'},400)
        self.request(family,'scan',{'folder':'Public','device':'test:sane','pages':2,'source':'adf','output':'png'},400)
        for prop,value in [('source','../../file'),('mode','evil'),('output','html')]:
            self.request(family,'scan',{'folder':'Public','device':'test:sane',prop:value},400)

    def test_contributor_multipage_pdf_to_allowed_directory(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        with patch('server.acquire_scan',side_effect=self.mock_scan) as scan:
            result=self.request(family,'scan',{'folder':'Public','device':'test:sane',
                'name':'DossierMulti','pages':5,'source':'adf','mode':'gray',
                'output':'pdf','resolution':200},201)
            self.assertEqual(result['item']['name'],'DossierMulti.pdf')
            self.assertTrue((self.root/'Public'/'DossierMulti.pdf').is_file())
            self.assertEqual(scan.call_args.kwargs['pages'],5)
            self.assertEqual(scan.call_args.kwargs['source'],'adf')
            self.assertEqual(scan.call_args.kwargs['mode'],'gray')

    def test_private_multipage_scan_denied_before_hardware(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        with patch('server.acquire_scan') as scan:
            self.request(family,'scan',{'folder':'Prive','device':'test:sane',
                'name':'Privé','pages':3,'source':'adf'},403)
            scan.assert_not_called()
    def test_scanner_discovery_and_permission(self):
        family=self.login('famille','SecureFamilyPhrase2026')
        with patch('server.list_scanners',return_value=[{'id':'airscan:a','label':'Network scanner'}]):
            result=self.request(family,'scanners?folder=Public')
        self.assertEqual(result['devices'][0]['id'],'airscan:a')
    def test_scanner_support_refuses_unlisted_devices(self):
        with patch('scanner_support.shutil.which',return_value='/bin/scanimage'),patch('scanner_support.list_scanners',return_value=[{'id':'scanner-ok'}]):
            with self.assertRaises(scanner_support.ScannerError):
                scanner_support.acquire_scan('scanner-unknown',Path(self.temp.name)/'out.png')


class ScannerDiscoveryFormattingTests(unittest.TestCase):
    """Régression : la découverte réseau Brother/HP renvoie parfois du HTML."""

    @staticmethod
    def _list(stdout, returncode=0):
        from types import SimpleNamespace
        process = SimpleNamespace(stdout=stdout, stderr='', returncode=returncode)
        with patch('scanner_support.shutil.which', return_value='/usr/bin/scanimage'), \
             patch('scanner_support.subprocess.run', return_value=process) as execute:
            result = scanner_support.list_scanners()
        self_arg = execute.call_args.args[0][1]
        assert '--formatted-device-list=' in self_arg
        return result

    def test_html_before_scanners_does_not_hide_real_devices(self):
        bogus = '<?xml version="1.0"?>\n<!DOCTYPE html>\n'
        bogus += ('<html><body>Brother management</body></html>\n' * 300)
        bogus += 'escl:https://192.168.1.24:443\tBrother\tMFC-L3740CDW series\n'
        bogus += 'airscan:e0:HP Envy 6100e series\tHP\tEnvy 6100e series\n'
        result = self._list(bogus)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]['id'], 'escl:https://192.168.1.24:443')
        self.assertEqual(result[0]['label'], 'Brother MFC-L3740CDW series')
        self.assertEqual(result[1]['label'], 'HP Envy 6100e series')

    def test_unformatted_and_fake_html_records_are_skipped(self):
        output = ('<!doctype html>\n'
                  'device `airscan:fake\' is a scanner\n'
                  'https://printer/web\t<html>\tAccess page\n'
                  'escl:https://192.168.1.15:443\tHP\tEnvy 6100e\n'
                  'escl:https://192.168.1.15:443\tHP\tEnvy 6100e\n')
        devices = self._list(output)
        self.assertEqual(devices, [{'id': 'escl:https://192.168.1.15:443',
                                    'label': 'HP Envy 6100e'}])

    def test_partial_backend_error_still_reports_valid_sane_devices(self):
        result = self._list('airscan:e1:Brother MFC-L3740CDW series\tBrother\tMFC-L3740CDW\n', 1)
        self.assertEqual(len(result), 1)


class MultipageSaneBackendTests(unittest.TestCase):
    """Exerce le vrai constructeur de commandes ADF sans scanner physique."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.png=bytes.fromhex('89504e470d0a1a0a')+b'Fake-test-png-binary-content-longer-than-32-bytes'

    def _fake_run(self, command, **kwargs):
        from types import SimpleNamespace
        if command[0] == '/usr/bin/scanimage':
            if any(x.startswith('--batch=') for x in command):
                count=int(next(x.partition('=')[2] for x in command if x.startswith('--batch-count=')))
                for page in range(1,count+1):
                    (Path(kwargs['cwd'])/f'page-{page:03d}.png').write_bytes(self.png)
            else:
                name=next(x.partition('=')[2] for x in command if x.startswith('--output-file='))
                Path(name).write_bytes(self.png)
        if command[0] == '/usr/bin/img2pdf':
            Path(command[command.index('--output')+1]).write_bytes(b'%PDF-1.4\nFake multi-page PDF for test\n')
        return SimpleNamespace(returncode=0,stdout='',stderr='')

    def _run(self,**options):
        with patch('scanner_support.list_scanners',return_value=[{'id':'airscan:e1:Brother','label':'Brother'}]), \
             patch('scanner_support.shutil.which',side_effect=lambda cmd: '/usr/bin/'+cmd), \
             patch('scanner_support.subprocess.run',side_effect=self._fake_run) as command:
            output=scanner_support.acquire_scan('airscan:e1:Brother',self.root/'single.png',
                self.root/'multi.pdf',300,**options)
        return output,command

    def test_adf_four_pages_produces_a_single_pdf(self):
        output,command=self._run(pages=4,source='adf',mode='gray',output='pdf')
        self.assertEqual(output,self.root/'multi.pdf')
        args=command.call_args_list[0].args[0]
        self.assertIn('--batch-count=4',args)
        self.assertIn('--source=ADF',args)
        self.assertIn('--mode=Gray',args)
        self.assertEqual(len(list(self.root.glob('page-*.png'))),4)

    def test_flatbed_png_capture(self):
        output,command=self._run(pages=1,source='flatbed',mode='color',output='png')
        self.assertEqual(output,self.root/'single.png')
        args=command.call_args_list[0].args[0]
        self.assertIn('--source=Flatbed',args)
        self.assertIn('--mode=Color',args)
        self.assertEqual(command.call_count,1)

    def test_multipage_rejected_without_adf(self):
        with self.assertRaisesRegex(scanner_support.ScannerError,'ADF'):
            self._run(pages=2,source='auto',output='pdf')

    def test_multipage_rejected_without_img2pdf(self):
        with patch('scanner_support.list_scanners',return_value=[{'id':'airscan:e1:Brother'}]), \
             patch('scanner_support.shutil.which',side_effect=lambda cmd:'/usr/bin/scanimage' if cmd=='scanimage' else None):
            with self.assertRaisesRegex(scanner_support.ScannerError,'img2pdf'):
                scanner_support.acquire_scan('airscan:e1:Brother',self.root/'single.png',
                    self.root/'multi.pdf',300,pages=3,source='adf')

    def test_missing_adf_page_refuses_partial_pdf(self):
        from types import SimpleNamespace
        def scan_only_two(command,**kwargs):
            for page in (1,2):
                (Path(kwargs['cwd'])/f'page-{page:03d}.png').write_bytes(self.png)
            return SimpleNamespace(returncode=0,stdout='',stderr='')
        with patch('scanner_support.list_scanners',return_value=[{'id':'airscan:e1:Brother'}]), \
             patch('scanner_support.shutil.which',side_effect=lambda cmd:'/usr/bin/'+cmd), \
             patch('scanner_support.subprocess.run',side_effect=scan_only_two):
            with self.assertRaisesRegex(scanner_support.ScannerError,'incomplète'):
                scanner_support.acquire_scan('airscan:e1:Brother',self.root/'single.png',
                    self.root/'multi.pdf',300,pages=3,source='adf')
            self.assertFalse((self.root/'multi.pdf').exists())
