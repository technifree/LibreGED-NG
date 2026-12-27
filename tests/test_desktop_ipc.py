import os
import queue
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from desktop_ipc import DesktopChannel
from runtime_profile import ProfileLock


@unittest.skipUnless(sys.platform == 'linux', 'Linux desktop IPC')
class DesktopIPCTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = Path(self.temp.name) / 'profile'
        self.events = queue.Queue()

    def channel(self, data=None, events=None):
        obj = DesktopChannel(data or self.profile, events or self.events)
        self.addCleanup(obj.close)
        return obj

    def test_existing_controller_acknowledges_open_and_show(self):
        primary = self.channel()
        self.assertTrue(primary.claim())
        self.assertFalse(self.channel().claim())
        self.assertEqual(self.events.get(timeout=1), ('desktop-activate', 'open'))
        self.assertFalse(self.channel().claim(show=True))
        self.assertEqual(self.events.get(timeout=1), ('desktop-activate', 'show'))
        primary.close()
        self.assertTrue(self.channel().claim())

    def test_different_profiles_are_independent(self):
        self.assertTrue(self.channel().claim())
        self.assertTrue(self.channel(self.profile.with_name('other')).claim())
        self.assertTrue(self.events.empty())

    def test_symlink_alias_resolves_to_same_profile(self):
        self.profile.mkdir()
        alias = self.profile.with_name('alias')
        alias.symlink_to(self.profile, target_is_directory=True)
        self.assertTrue(self.channel().claim())
        self.assertFalse(self.channel(alias).claim())
        self.assertEqual(self.events.get(timeout=1), ('desktop-activate', 'open'))

    def test_protocol_cannot_send_url_or_quit(self):
        primary = self.channel()
        self.assertTrue(primary.claim())
        for command in (b'QUIT\n', b'http://foo\n', b'OPEN\nEVIL', b'x'*32):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
                peer.settimeout(1)
                peer.connect(primary.address)
                peer.sendall(command)
                peer.shutdown(socket.SHUT_WR)
                try: self.assertEqual(peer.recv(16), b'')
                except ConnectionResetError: pass
        self.assertTrue(self.events.empty())

    def test_peer_uid_check_applies_to_server(self):
        primary = self.channel()
        self.assertTrue(primary.claim())
        with patch.object(DesktopChannel, '_same_user', return_value=False):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
                peer.connect(primary.address)
                peer.sendall(b'OPEN\n')
                peer.shutdown(socket.SHUT_WR)
                try: self.assertEqual(peer.recv(16), b'')
                except ConnectionResetError: pass
        self.assertTrue(self.events.empty())

    def test_peer_uid_check_applies_to_client(self):
        primary = self.channel()
        self.assertTrue(primary.claim())
        with patch.object(DesktopChannel, '_same_user', return_value=False):
            with self.assertRaises(PermissionError): self.channel().claim()

    def test_engine_lock_unchanged(self):
        self.assertTrue(self.channel().claim())
        with ProfileLock(self.profile):
            with self.assertRaises(RuntimeError):
                with ProfileLock(self.profile): pass
            self.assertFalse(self.channel().claim())
        with ProfileLock(self.profile): pass
        self.assertTrue((self.profile / '.instance.lock').is_file())

    def test_duplicate_run_never_creates_another_controller(self):
        from desktop_launcher import run
        self.assertTrue(self.channel().claim())
        with patch('desktop_launcher._run_controller') as controller:
            self.assertEqual(run(['--data', str(self.profile)]), 0)
            controller.assert_not_called()
        self.assertEqual(self.events.get(timeout=1), ('desktop-activate', 'open'))


if __name__ == '__main__': unittest.main()
