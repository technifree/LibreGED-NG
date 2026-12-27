import importlib.util
import queue
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from desktop_native_tray import menu_properties, dispatch_menu, registered_item, interfaces
from desktop_preferred_tray import Tray

ROOT = Path(__file__).resolve().parents[1]


class NativeMenuTests(unittest.TestCase):
    def test_menu_languages_and_separator(self):
        fr, en = menu_properties(True), menu_properties(False)
        self.assertEqual(fr[1]['label'], ('s', 'Ouvrir LibreGED'))
        self.assertEqual(fr[2]['label'], ('s', 'Récupération'))
        self.assertEqual(fr[4]['label'], ('s', 'Quitter LibreGED'))
        self.assertEqual(en[4]['label'], ('s', 'Quit LibreGED'))
        self.assertEqual(fr[3]['type'], ('s', 'separator'))

    def test_only_clicked_action_is_dispatched(self):
        events = queue.Queue()
        for item, action in ((1,'open'), (2,'recovery'), (4,'quit')):
            self.assertTrue(dispatch_menu(events, item, 'hovered'))
            self.assertTrue(events.empty())
            self.assertTrue(dispatch_menu(events, item, 'clicked'))
            self.assertEqual(events.get_nowait(), ('tray-action', action))
        self.assertTrue(dispatch_menu(events, 3, 'clicked'))
        self.assertFalse(dispatch_menu(events, 99, 'clicked'))
        self.assertTrue(events.empty())

    def test_registration_matches_exact_unique_name(self):
        self.assertTrue(registered_item([':1.2/StatusNotifierItem'], ':1.2'))
        self.assertTrue(registered_item([':1.2'], ':1.2'))
        self.assertFalse(registered_item([':1.20/StatusNotifierItem'], ':1.2'))
        self.assertFalse(registered_item([':1.2/other'], ':1.2'))

    @unittest.skipUnless(importlib.util.find_spec('dbus_next') and importlib.util.find_spec('PIL'), 'Optional dbus-next/Pillow unavailable')
    def test_real_dbus_interface_signatures_and_icon(self):
        from dbus_next.service import ServiceInterface
        item, menu = interfaces(queue.Queue(), ROOT / 'web/assets/pwa-192.png', True)
        props = {p.name:p.signature for p in item.introspect().properties}
        self.assertEqual(props['Menu'], 'o')
        self.assertEqual(props['IconPixmap'], 'a(iiay)')
        method = next(m for m in menu.introspect().methods if m.name == 'GetLayout')
        self.assertEqual(''.join(a.signature for a in method.out_args), 'u(ia{sv}av)')


class BackendSelectionTests(unittest.TestCase):
    def setUp(self):
        self.events = queue.Queue()
        self.tray = Tray(self.events, Path('icon'), True)
        self.addCleanup(self.tray.stop)

    @staticmethod
    def backend(mode, instances):
        class Fake:
            def __init__(self, events, *args):
                self.events = events
                self.stopped = threading.Event()
                instances.append(self)
            def start(self):
                if mode == 'absent': return False
                if mode == 'fail': self.events.put(('tray-lost', None))
                else: self.events.put(('tray-ready', None))
                return True
            def stop(self): self.stopped.set()
        return Fake

    def test_native_first_and_panel_loss(self):
        native, fallback = [], []
        with patch('desktop_preferred_tray.NativeTray', self.backend('ready', native)), patch('desktop_preferred_tray.XEmbedTray', self.backend('ready', fallback)):
            self.tray.start()
            self.assertEqual(self.events.get(timeout=2), ('tray-ready', 'native'))
            native[0].events.put(('tray-action','open'))
            self.assertEqual(self.events.get(timeout=2), ('tray-action','open'))
            native[0].events.put(('tray-lost',None))
            self.assertEqual(self.events.get(timeout=2), ('tray-lost', None))
            self.assertTrue(native[0].stopped.is_set())
            self.assertEqual(fallback, [])

    def test_native_failure_uses_xembed(self):
        native, fallback = [], []
        with patch('desktop_preferred_tray.NativeTray', self.backend('fail', native)), patch('desktop_preferred_tray.XEmbedTray', self.backend('ready', fallback)):
            self.tray.start()
            self.assertEqual(self.events.get(timeout=2), ('tray-ready', 'xembed'))
            self.assertTrue(native[0].stopped.is_set())
            fallback[0].events.put(('tray-action','controller'))
            self.assertEqual(self.events.get(timeout=2), ('tray-action','controller'))
            self.tray.stop()
            self.assertTrue(fallback[0].stopped.is_set())

    def test_no_backend_keeps_controller(self):
        native, fallback = [], []
        with patch('desktop_preferred_tray.NativeTray', self.backend('absent', native)), patch('desktop_preferred_tray.XEmbedTray', self.backend('absent', fallback)):
            self.tray.start()
            self.assertEqual(self.events.get(timeout=2), ('tray-lost',None))
            self.assertTrue(self.events.empty())


if __name__ == '__main__': unittest.main()
