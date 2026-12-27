import os
import queue
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from desktop_tray import Tray, tray_available


class TrayTests(unittest.TestCase):
    def test_without_display(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(tray_available())
            tray = Tray(queue.Queue(), Path('missing'), True)
            self.assertFalse(tray.start())
            self.assertIsNone(tray.thread)

    def test_docking_check_rejects_unmapped_or_root_windows(self):
        connection = Mock()
        connection.get_default_screen.return_value = 0
        display = SimpleNamespace(Display=Mock(return_value=connection))
        xlib = SimpleNamespace(display=display, X=SimpleNamespace(IsViewable=2,IsUnviewable=1))
        with patch.dict(os.environ, {'DISPLAY': ':99'}), patch.object(sys, 'platform','linux'), patch.dict(sys.modules, {'Xlib':xlib}):
            connection.get_selection_owner.return_value = 0
            self.assertFalse(tray_available())
            connection.get_selection_owner.return_value = SimpleNamespace(id=1)
            self.assertTrue(tray_available())
            window = connection.create_resource_object.return_value
            window.query_tree.return_value = SimpleNamespace(parent=SimpleNamespace(id=1), root=SimpleNamespace(id=1))
            self.assertFalse(tray_available(123))
            window.query_tree.return_value.parent.id = 2
            window.get_attributes.return_value.map_state = 1
            self.assertFalse(tray_available(123))
            self.assertTrue(tray_available(123,require_viewable=False))
            window.get_attributes.return_value.map_state = 2
            self.assertTrue(tray_available(123))
            self.assertEqual(connection.close.call_count,6)

    def test_host_disappearance_notifies_and_stops(self):
        tray = Tray(queue.Queue(), Path('missing'), True)
        tray.icon = Mock()
        tray.ready.set()
        # Avoid sleeping a full second in the monitor.
        cancel = threading.Event()
        tray.cancelled = cancel
        with patch('desktop_tray.tray_available', side_effect=[True,False]), patch.object(cancel,'wait',return_value=False):
            tray._monitor(42)
        self.assertEqual(tray.events.get_nowait(),('tray-ready',None))
        self.assertEqual(tray.events.get_nowait(),('tray-lost',None))
        self.assertTrue(cancel.is_set())
        self.assertTrue(tray.stop_started)

    def test_stop_before_ready_cancels_without_calling_backend(self):
        tray = Tray(queue.Queue(), Path('missing'), True)
        tray.icon = Mock()
        tray.stop()
        self.assertTrue(tray.cancelled.is_set())
        tray.icon.stop.assert_not_called()
        tray.ready.set()
        tray.stop()
        self.assertTrue(tray.stop_started)
        tray.stop()


if __name__ == '__main__': unittest.main()
