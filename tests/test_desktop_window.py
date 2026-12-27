import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from desktop_window import DesktopWindow, X11Windows, local_url, owns_private_browser


@unittest.skipUnless(sys.platform == "linux", "Linux X11 window tests")
class WindowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now = 0
        self.view = DesktopWindow(temp.name, force_browser=True, clock=lambda: self.now)
        self.view.browser = '/usr/bin/chromium'
        self.view.windows = Mock()
        self.view.windows.count.return_value = 0
        self.process = Mock()
        self.process.poll.return_value = None
        self.spawn = self.enterContext(patch('desktop_window.subprocess.Popen', return_value=self.process))
        self.standard = self.enterContext(patch('desktop_window.open_browser'))
        self.url = 'http://127.0.0.1:8765/'

    def tick(self):
        self.now += .3
        return self.view.tick()

    def test_only_local_http_uses_app(self):
        self.assertTrue(local_url(self.url))
        self.assertFalse(local_url('https://192.168.1.1:8765/'))
        self.assertFalse(local_url('http://127.0.0.1@other.example/'))
        self.view.request('https://192.168.1.1:8765/')
        self.standard.assert_called_once()
        self.spawn.assert_not_called()

    def test_many_clicks_while_starting_create_one_process(self):
        for _ in range(10):
            self.assertEqual(self.view.request(self.url), 'app')
        self.spawn.assert_called_once()
        command = self.spawn.call_args.args[0]
        self.assertIn('--app='+self.url, command)
        self.assertIn('--class='+self.view.window_class, command)
        self.assertNotIn('--no-sandbox', command)
        self.assertEqual(self.view.profile.stat().st_mode & 0o777, 0o700)
        self.view.windows.count.return_value = 1
        self.tick()
        self.view.request(self.url)
        self.view.windows.focus.assert_called()
        self.spawn.assert_called_once()

    def test_close_then_reopen(self):
        self.view.request(self.url)
        self.view.windows.count.return_value = 1
        self.tick()
        self.view.windows.count.return_value = 0
        self.view.request(self.url)
        self.spawn.assert_called_once()
        self.process.poll.return_value = 0
        self.tick()
        self.assertEqual(self.spawn.call_count, 2)

    def test_setup_transition_closes_old_view_before_launching_library(self):
        self.view.request(self.url+'#setup-token')
        self.view.windows.count.return_value = 1
        self.tick()
        self.view.request(self.url)
        self.view.windows.close.assert_called_once()
        self.spawn.assert_called_once()
        self.view.windows.count.return_value = 0
        self.process.poll.return_value = 0
        self.tick()
        self.assertEqual(self.spawn.call_count, 2)
        self.assertIn('--app='+self.url, self.spawn.call_args.args[0])

    def test_stale_window_is_closed_before_opening_new_url(self):
        self.view.windows.count.return_value = 1
        self.view.request(self.url)
        self.view.windows.close.assert_called_once()
        self.spawn.assert_not_called()
        self.view.windows.count.return_value = 0
        self.tick()
        self.spawn.assert_called_once()

    def test_failed_browser_start_never_loops(self):
        self.view.request(self.url)
        self.process.poll.return_value = 1
        self.assertEqual(self.tick(), 'error')
        self.assertEqual(self.view.request(self.url), 'error')
        self.spawn.assert_called_once()
        self.standard.assert_not_called()

    def test_no_compatible_browser_falls_back(self):
        self.view.browser = None
        self.assertEqual(self.view.request(self.url), 'browser')
        self.standard.assert_called_once_with(self.url)
        for _ in range(5):
            self.assertEqual(self.view.request(self.url), 'browser-existing')
        self.standard.assert_called_once_with(self.url)
        self.assertEqual(self.view.request(self.url, manual=True), 'browser')
        self.assertEqual(self.standard.call_count, 2)
        self.spawn.assert_not_called()

    def test_network_mode_still_opens_browser(self):
        self.view.browser = None
        address = 'https://192.168.1.1:8765/'
        for _ in range(2):
            self.assertEqual(self.view.request(address), 'browser')
        self.assertEqual(self.standard.call_count, 2)

    def test_failed_fallback_can_retry(self):
        self.view.browser = None
        self.standard.return_value = False
        self.assertEqual(self.view.request(self.url), 'error')
        self.standard.return_value = True
        self.assertEqual(self.view.request(self.url), 'browser')
        self.assertEqual(self.standard.call_count, 2)

    def test_detect_all_vivaldi_commands(self):
        for executable in ('vivaldi-stable', 'vivaldi', 'vivaldi-snapshot'):
            with self.subTest(executable=executable), \
                    patch('desktop_window.sys.platform', 'linux'), \
                    patch.dict(os.environ, {'DISPLAY': ':0', 'XDG_SESSION_TYPE': 'x11'}, clear=True), \
                    patch.object(X11Windows, 'supported', return_value=True), \
                    patch('desktop_window.shutil.which', side_effect=lambda name: '/usr/bin/'+name if name == executable else None):
                view = DesktopWindow(self.view.data)
                self.assertEqual(view.browser, '/usr/bin/'+executable)
                self.assertEqual(view.diagnostic()['mode'], 'application')
                self.assertEqual(view.diagnostic()['reason'], 'app')

    def test_diagnostic_reports_wayland_or_missing_browser(self):
        with patch('desktop_window.sys.platform', 'linux'), \
                patch.dict(os.environ, {'DISPLAY': ':0', 'XDG_SESSION_TYPE': 'wayland'}, clear=True):
            self.assertEqual(DesktopWindow(self.view.data).diagnostic()['reason'], 'wayland-not-supported')
        with patch('desktop_window.sys.platform', 'linux'), \
                patch.dict(os.environ, {'DISPLAY': ':0', 'XDG_SESSION_TYPE': 'x11'}, clear=True), \
                patch.object(X11Windows, 'supported', return_value=True), \
                patch('desktop_window.shutil.which', return_value=None):
            self.assertEqual(DesktopWindow(self.view.data).diagnostic()['reason'], 'no-compatible-browser')

    def test_private_process_requires_exact_profile_and_local_app(self):
        proc_root = self.view.data / 'proc'
        process = proc_root / '123'
        process.mkdir(parents=True)
        cmdline = process / 'cmdline'
        exact = b'--user-data-dir=' + os.fsencode(self.view.profile)
        app = b'--app=http://127.0.0.1:8765/'
        def write(*args):
            cmdline.write_bytes(b'\0'.join((b'vivaldi', *args, b'')))
        write(exact, app)
        self.assertTrue(owns_private_browser(123, self.view.profile, proc_root=proc_root))
        for args in ((exact+b'-other', app), (exact,), (exact, b'--app=https://example.com/'), (app,)):
            write(*args)
            self.assertFalse(owns_private_browser(123, self.view.profile, proc_root=proc_root))
        self.assertFalse(owns_private_browser(-1, self.view.profile, proc_root=proc_root))
        # Debian Chromium can flatten argv into one process-title string.
        cmdline.write_bytes(b'vivaldi ' + app + b' --class=generic ' + exact + b' --ozone-platform=x11 --no-first-run\0')
        self.assertTrue(owns_private_browser(123, self.view.profile, proc_root=proc_root))
        cmdline.write_bytes(b'vivaldi ' + app + b' ' + exact + b' other --ozone-platform=x11 --no-first-run\0')
        self.assertFalse(owns_private_browser(123, self.view.profile, proc_root=proc_root))
        cmdline.write_bytes(b'vivaldi ' + exact + b' --ozone-platform=x11 --no-first-run\0')
        self.assertFalse(owns_private_browser(123, self.view.profile, proc_root=proc_root))
        write(exact, app)
        with patch('desktop_window.os.getuid', return_value=process.stat().st_uid+1):
            self.assertFalse(owns_private_browser(123, self.view.profile, proc_root=proc_root))

    def test_x11_class_fallback_excludes_personal_windows(self):
        # Xlib methods are mocked, the private-profile verification is tested separately.
        try:
            import Xlib  # noqa: F401
        except ImportError:
            self.skipTest('Xlib not installed')
        windows = X11Windows(self.view.window_class, self.view.profile)
        d = Mock()
        d.intern_atom.side_effect = lambda name, **kwargs: name
        d.screen.return_value.root.get_full_property.return_value = Mock(value=[1, 2, 3])
        def window(pid, kind):
            w = Mock()
            w.get_wm_class.return_value = ('vivaldi', 'Vivaldi-stable')
            w.get_full_property.side_effect = lambda atom, typ: Mock(value=[pid] if atom == '_NET_WM_PID' else [kind])
            return w
        private = window(12, '_NET_WM_WINDOW_TYPE_NORMAL')
        personal = window(13, '_NET_WM_WINDOW_TYPE_NORMAL')
        dialog = window(12, '_NET_WM_WINDOW_TYPE_DIALOG')
        d.create_resource_object.side_effect = lambda kind, wid: {1: private, 2: personal, 3: dialog}[wid]
        with patch('desktop_window.owns_private_browser', side_effect=lambda pid, profile: pid == 12):
            self.assertEqual(windows._matching(d), [private])
            personal.get_wm_class.return_value = ('app', self.view.window_class)
            self.assertEqual(windows._matching(d), [personal])

    def test_private_profile_rejects_symlink(self):
        dest = self.view.data / 'other'
        dest.mkdir()
        self.view.profile.symlink_to(dest, target_is_directory=True)
        self.assertEqual(self.view.request(self.url), 'error')
        self.spawn.assert_not_called()

    def test_stop_cancels_pending_open(self):
        self.view.request(self.url)
        self.view.request(self.url)
        self.view.close()
        self.assertIsNone(self.view.pending)
        self.view.windows.close.assert_called_once()


if __name__ == '__main__': unittest.main()
