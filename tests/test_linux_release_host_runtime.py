import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'packaging'))
from linux_runtime_policy import remove_host_runtimes, verify


class HostRuntimeTests(unittest.TestCase):
    def test_removal_preserves_other_libraries(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'libstdc++.so.6.0.30').touch()
            (p / 'libstdc++.so.6').symlink_to('libstdc++.so.6.0.30')
            (p / 'libgcc_s.so.1').touch()
            (p / 'libssl.so.3').touch()
            remove_host_runtimes(p)
            self.assertEqual(sorted(x.name for x in p.iterdir()), ['libssl.so.3'])
            verify(p)

    def test_rejects_bundled_gcc(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'libgcc_s.so.1').touch()
            with self.assertRaises(RuntimeError):
                verify(p)

    def test_readline_still_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'libreadline.so.8').touch()
            with self.assertRaises(RuntimeError):
                verify(p)
