import sys
import tempfile
import unittest
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'packaging'))
from windows_runtime_policy import filter_binaries, verify
from windows_source_notice import compare_and_copy

class Redistribution(unittest.TestCase):
    def test_filter(self):
        names = ['api-ms-win-crt-runtime-l1-1-0.dll', 'ucrtbase.dll', 'VCRUNTIME140_1.dll', 'sub/MSVCP140.dll', 'python313.dll', 'libssl-3.dll', 'PIL/_imaging.pyd']
        self.assertEqual([x[0] for x in filter_binaries([(n, 'origin', 'BINARY') for n in names])], names[-3:])
    def test_final_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'python313.dll'; p.touch(); verify(d)
            (Path(d)/'VCRUNTIME140.dll').touch()
            with self.assertRaises(RuntimeError): verify(d)
    def test_matching_real_archive(self):
        archive = ROOT/'packaging/third_party/pystray/pystray_0.19.5.orig.tar.gz'
        with tempfile.TemporaryDirectory() as d:
            installed = Path(d)/'installed'; output = Path(d)/'out'
            with tarfile.open(archive) as tar:
                for m in tar.getmembers():
                    if m.isfile() and m.name.startswith('pystray-0.19.5/lib/pystray/') and m.name.endswith('.py'):
                        p = installed/m.name.split('/',3)[3]; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(tar.extractfile(m).read())
            self.assertGreater(compare_and_copy(archive, installed, output), 0)
            (installed/'__init__.py').write_text('changed')
            with self.assertRaises(ValueError): compare_and_copy(archive, installed, output)

if __name__ == '__main__': unittest.main()
