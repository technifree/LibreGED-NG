import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import distribution_runtime as runtime
import libreged_launcher as launcher

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_source_companion_command(self):
        with patch.object(sys, 'frozen', False, create=True):
            self.assertEqual(runtime.companion_command(ROOT), [sys.executable, str(ROOT / 'companion' / 'companion.py'), '--stdin-ticket'])

    def test_frozen_companion_command(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'linux'), patch.object(sys, 'executable', '/opt/LibreGED-NG'):
            self.assertEqual(runtime.companion_command(ROOT), ['/opt/LibreGED-NG', '--companion', '--stdin-ticket'])

    def test_external_environment_isolated(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'linux'), patch.dict(os.environ, {'LD_LIBRARY_PATH': '/bundle', 'LD_LIBRARY_PATH_ORIG': '/system'}, clear=True):
            self.assertEqual(runtime.external_environment()['LD_LIBRARY_PATH'], '/system')
            self.assertEqual(os.environ['LD_LIBRARY_PATH'], '/bundle')
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'linux'), patch.dict(os.environ, {'LD_LIBRARY_PATH': '/bundle'}, clear=True):
            self.assertNotIn('LD_LIBRARY_PATH', runtime.external_environment())

    def test_source_environment_untouched(self):
        with patch.object(sys, 'frozen', False, create=True), patch.dict(os.environ, {'LD_LIBRARY_PATH': '/custom'}):
            self.assertEqual(runtime.external_environment()['LD_LIBRARY_PATH'], '/custom')

    def test_server_dispatch_always_installed(self):
        def verify():
            self.assertEqual(sys.argv[1:], ['--installed', '--data', 'test-data'])
        old = sys.argv
        with patch('server.main', side_effect=verify) as main:
            self.assertEqual(launcher.main(['--data', 'test-data']), 0)
        main.assert_called_once()
        self.assertIs(sys.argv, old)

    def test_companion_dispatch(self):
        with patch('companion.companion.main', return_value=7) as main:
            self.assertEqual(launcher.main(['--companion', '--stdin-ticket']), 7)
        main.assert_called_once_with(['--stdin-ticket'])

    def test_recovery_dispatch(self):
        with patch('sauvegarde_gui.run') as run:
            self.assertEqual(launcher.main(['--recovery', '--data', 'my-profile']), 0)
        run.assert_called_once_with('my-profile')

    def test_source_self_check(self):
        proc = subprocess.run([sys.executable, str(ROOT / 'libreged_launcher.py'), '--self-check'], cwd=ROOT.parent, capture_output=True, text=True, check=True, timeout=30)
        report = json.loads(proc.stdout)
        self.assertEqual(report['version'], '0.8.0-alpha3')
        self.assertIs(report['frozen'], False)
        self.assertTrue(report['crypto'] and report['resources'])


if __name__ == '__main__':
    unittest.main()
