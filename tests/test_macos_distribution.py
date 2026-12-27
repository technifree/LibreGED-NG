import json
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from libreged_launcher import main
from desktop_window import DesktopWindow

ROOT=Path(__file__).resolve().parents[1]
class MacOSContracts(unittest.TestCase):
    def test_finder_launch_dispatch(self):
        with patch.object(sys,'platform','darwin'),patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable','/Applications/LibreGED NG.app/Contents/MacOS/LibreGED-NG'),patch('desktop_launcher.run',return_value=0) as run:
            self.assertEqual(main([]),0);run.assert_called_once_with([])

    def test_browser_fallback(self):
        with tempfile.TemporaryDirectory() as name,patch.object(sys,'platform','darwin'),patch('desktop_window.open_browser',return_value=True) as browser:
            view=DesktopWindow(name);self.assertEqual(view.diagnostic()['mode'],'browser')
            url='http://127.0.0.1:8765/'
            self.assertEqual(view.request(url),'browser')
            self.assertEqual(view.request(url),'browser-existing')
            browser.assert_called_once_with(url)

    @unittest.skipIf(sys.platform=='win32','POSIX socket test')
    def test_mac_activation_and_reclaim(self):
        from desktop_ipc_macos import MacDesktopChannel
        with tempfile.TemporaryDirectory() as name:
            events=queue.Queue();first=MacDesktopChannel(name,events);second=MacDesktopChannel(name,queue.Queue())
            try:
                self.assertTrue(first.claim());self.assertFalse(second.claim(show=True))
                self.assertEqual(events.get(timeout=3),('desktop-activate','show'))
            finally:second.close();first.close()
            third=MacDesktopChannel(name,queue.Queue())
            try:self.assertTrue(third.claim())
            finally:third.close()

if __name__=='__main__':unittest.main()
