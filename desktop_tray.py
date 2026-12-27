"""Optional Linux XEmbed tray, with positive docking check and safe fallback."""
import os
import sys
import threading
import time


def tray_available(window_id=None, *, require_viewable=True):
    if sys.platform != 'linux' or not os.environ.get('DISPLAY'):
        return False
    try:
        from Xlib import X, display
        connection = display.Display()
        try:
            selection = connection.intern_atom('_NET_SYSTEM_TRAY_S%d' % connection.get_default_screen())
            owner = connection.get_selection_owner(selection)
            if not getattr(owner, 'id', owner):
                return False
            if window_id is None:
                return True
            window = connection.create_resource_object('window', window_id)
            tree = window.query_tree()
            mapped = window.get_attributes().map_state
            return tree.parent.id != tree.root.id and (mapped == X.IsViewable or (not require_viewable and mapped == X.IsUnviewable))
        finally:
            connection.close()
    except Exception:
        return False


class Tray:
    def __init__(self, events, image_path, french):
        self.events = events
        self.image_path = image_path
        self.french = french
        self.icon = None
        self.cancelled = threading.Event()
        self.ready = threading.Event()
        self.stop_lock = threading.Lock()
        self.stop_started = False
        self.thread = None

    def start(self):
        if not tray_available():
            return False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True

    def _run(self):
        try:
            # The pinned Xorg backend supports a primary-click action only.
            # A click reveals the styled fallback controller; no Tk calls here.
            os.environ['PYSTRAY_BACKEND'] = 'xorg'
            import pystray
            from Xlib import X
            from PIL import Image
            with Image.open(self.image_path) as source:
                image = source.convert('RGBA').resize((64,64))
            menu = pystray.Menu(pystray.MenuItem(
                'Commandes LibreGED' if self.french else 'LibreGED controls',
                lambda *_: self.events.put(('tray-action', 'controller')), default=True))
            icon = pystray.Icon('libreged-ng', image, 'LibreGED NG', menu)
            # Subscribe explicitly to primary-button events on our own window.
            # This also works with hosts that do not forward button events.
            icon._window.change_attributes(event_mask=X.ExposureMask | X.StructureNotifyMask | X.ButtonPressMask)
            icon._display.sync()
            self.icon = icon
            def ready(instance):
                try:
                    if not self.cancelled.is_set():
                        instance.visible = True
                    self.ready.set()
                    if self.cancelled.is_set():
                        self.stop()
                        return
                    # pystray 0.19.5 can report visible before the XEmbed host
                    # reparents/maps its window. Check via an independent X connection.
                    window_id = instance._window.id
                    threading.Thread(target=self._monitor, args=(window_id,), daemon=True).start()
                except Exception:
                    self.ready.set()
                    self.events.put(('tray-lost', None))
                    self.stop()
            if not self.cancelled.is_set():
                icon.run(setup=ready)
        except Exception:
            pass
        finally:
            self.events.put(('tray-lost', None))

    def _monitor(self, window_id):
        deadline = time.monotonic() + 4
        while not self.cancelled.is_set() and time.monotonic() < deadline:
            if tray_available(window_id):
                self.events.put(('tray-ready', None))
                break
            self.cancelled.wait(.2)
        else:
            if not self.cancelled.is_set():
                self.events.put(('tray-lost', None))
                self.stop()
            return
        # A panel can be restarted or its tray plugin removed at any time.
        while not self.cancelled.wait(1):
            if not tray_available(window_id, require_viewable=False):
                self.events.put(('tray-lost', None))
                self.stop()
                return

    def stop(self):
        self.cancelled.set()
        with self.stop_lock:
            if not self.ready.is_set() or self.stop_started or self.icon is None:
                return
            self.stop_started = True
        # Never block the Tk thread on a broken X connection.
        def finish():
            try:
                self.icon.stop()
            except Exception:
                pass
        threading.Thread(target=finish, daemon=True).start()
