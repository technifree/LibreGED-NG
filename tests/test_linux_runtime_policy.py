"""Tests for the Linux redistribution policy."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packaging'))

from linux_runtime_policy import verify


class LinuxRuntimePolicyTests(unittest.TestCase):

    def test_clean_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'libpython3.13.so.1.0').touch()
            (root / 'libsqlite3.so.0').touch()
            verify(root)

    def test_reject_readline_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'libreadline.so.8').touch()
            with self.assertRaises(RuntimeError):
                verify(root)

    def test_reject_readline_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'readline.cpython-313-x86_64-linux-gnu.so').touch()
            with self.assertRaises(RuntimeError):
                verify(root)

    def test_reject_nested_readline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            internal = root / '_internal'
            internal.mkdir()
            (internal / 'libreadline.so.8').touch()
            with self.assertRaises(RuntimeError):
                verify(root)


if __name__ == '__main__':
    unittest.main()
