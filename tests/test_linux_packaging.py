import importlib.util
import json
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('lg_linux_build',ROOT/'packaging/build_linux.py')
pack = importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)


@unittest.skipUnless(sys.platform == 'linux', 'Linux packaging')
class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.bundle=self.root/'bundle';self.bundle.mkdir()
        (self.bundle/'_internal').mkdir()
        report={'version':pack.VERSION,'frozen':True,'crypto':True,'resources':True}
        binary=self.bundle/'LibreGED-NG'
        pack.write(binary, '#!/bin/sh\nprintf \'%s\\n\' '+repr(json.dumps(report))+'\n',True)
        (self.bundle/'build-report.json').write_text(json.dumps({'bundle':report,'machine':platform.machine(),'smoke':'passed'}))
        self.output=self.root/'output';self.output.mkdir()

    def test_validate_bundle(self):
        self.assertEqual(pack.validate_bundle(self.bundle,platform.machine())['smoke'],'passed')
        with self.assertRaises(ValueError):pack.validate_bundle(self.bundle,'not-the-current-machine')

    def test_reject_external_links(self):
        (self.bundle/'_internal/escape').symlink_to(self.root)
        with self.assertRaises(ValueError):pack.validate_bundle(self.bundle,'x86_64')

    def test_appdir_launcher_and_desktop(self):
        appdir=pack.build_appdir(self.bundle,self.output)
        report=json.loads(subprocess.check_output([str(appdir/'AppRun'),'--self-check'],text=True))
        self.assertEqual(report['version'],pack.VERSION)
        self.assertTrue((appdir/'.DirIcon').resolve().is_file())
        self.assertIn('Terminal=false',(appdir/'libreged-ng.desktop').read_text())
        self.assertIn('Categories=Office;\n',(appdir/'libreged-ng.desktop').read_text())
        with self.assertRaises(FileExistsError):pack.build_appdir(self.bundle,self.output)

    @unittest.skipUnless(shutil.which('dpkg-deb'),'dpkg-deb absent')
    def test_deb_contents(self):
        deb=pack.build_deb(self.bundle,self.output,'amd64','2.41')
        self.assertEqual(subprocess.check_output(['dpkg-deb','-f',str(deb),'Package'],text=True).strip(),'libreged-ng')
        target=self.root/'extracted';subprocess.run(['dpkg-deb','-x',str(deb),str(target)],check=True)
        self.assertTrue((target/'opt/libreged-ng/LibreGED-NG').is_file())
        apps=target/'usr/share/applications'
        self.assertEqual({p.name for p in apps.glob('*.desktop')},{'libreged-ng.desktop','libreged-ng-recovery.desktop'})
        self.assertIn('Name=LibreGED NG\n',(apps/'libreged-ng.desktop').read_text())
        recovery=(apps/'libreged-ng-recovery.desktop').read_text()
        self.assertIn('--recovery',recovery)
        self.assertIn('Name[fr]=LibreGED NG : Récupération',recovery)
        self.assertNotIn('—',recovery)
        self.assertFalse((target/'home').exists())
        self.assertFalse((target/'var').exists())
        control=self.root/'control';subprocess.run(['dpkg-deb','-e',str(deb),str(control)],check=True)
        self.assertEqual({p.name for p in control.iterdir()},{'control'})

    def run_builder(self, tool):
        return subprocess.run([sys.executable,str(ROOT/'packaging/build_linux.py'),
                               '--format','appimage','--bundle',str(self.bundle),
                               '--output',str(self.output),'--appimagetool',str(tool)],
                              capture_output=True,text=True,timeout=30)

    def test_missing_appimagetool_is_reported_before_staging(self):
        result=self.run_builder(self.root/'missing')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('appimagetool introuvable',result.stderr)
        self.assertNotIn('Traceback',result.stderr)
        self.assertFalse(any(self.output.iterdir()))

    def test_non_executable_appimagetool(self):
        tool=self.root/'tool';pack.write(tool,'#!/bin/sh\nexit 0\n')
        result=self.run_builder(tool)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('non exécutable',result.stderr)
        self.assertNotIn('Traceback',result.stderr)
        self.assertFalse(any(self.output.iterdir()))

    def test_appimage_retry_preserves_old_appdir_and_partial(self):
        # Fake image tool: tests staging/cleanup, not a real AppImage format.
        tool=self.root/'tool'
        pack.write(tool, '#!/bin/sh\nset -eu\ncp "$2/usr/lib/libreged-ng/LibreGED-NG" "$3"\n',True)
        old=self.output/'LibreGED-NG.AppDir';old.mkdir();marker=old/'keep';marker.write_text('keep')
        target=self.output/f'LibreGED-NG-{pack.VERSION}-{pack.ARCHES[platform.machine()][1]}.AppImage'
        partial=self.output/(target.name+'.partial');partial.write_text('user file')
        for _ in range(2):
            result=self.run_builder(tool)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue(target.is_file())
            self.assertTrue((self.output/(target.name+'.sha256')).is_file())
            self.assertEqual(marker.read_text(),'keep')
            self.assertEqual(partial.read_text(),'user file')
            self.assertFalse(any(p.name.startswith(('.appimage-stage-','.image-')) for p in self.output.iterdir()))
        previous=target.read_bytes()
        pack.write(tool, '#!/bin/sh\nexit 2\n', True)
        result=self.run_builder(tool)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn('Traceback',result.stderr)
        self.assertEqual(target.read_bytes(),previous)
        self.assertFalse(any(p.name.startswith(('.appimage-stage-','.image-')) for p in self.output.iterdir()))

    def test_desktop_dispatch(self):
        import libreged_launcher
        with patch('desktop_launcher.run',return_value=0) as run:
            self.assertEqual(libreged_launcher.main(['--desktop','--data','test']),0)
        run.assert_called_once_with(['--data','test'])

if __name__=='__main__':unittest.main()
