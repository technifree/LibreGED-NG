"""Native Win32 notification menu through Pystray. Tk stays on its own thread."""
import threading


class Tray:
    def __init__(self, events, image_path, french):
        self.events, self.image_path, self.french = events, image_path, french
        self.cancelled = threading.Event()
        self.ready = threading.Event()
        self.icon = None
        self.thread = None
        self.lock = threading.Lock()
        self.stop_started = False

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True

    def _run(self):
        try:
            import os
            os.environ['PYSTRAY_BACKEND'] = 'win32'
            import pystray
            import win32gui
            from PIL import Image
            if not win32gui.FindWindow('Shell_TrayWnd', None):
                return
            labels = ('Ouvrir LibreGED', 'Récupération', 'Quitter LibreGED') if self.french else ('Open LibreGED', 'Recovery', 'Quit LibreGED')
            def action(value):
                return lambda *_: self.events.put(('tray-action', value))
            with Image.open(self.image_path) as source:
                image = source.convert('RGBA').resize((64, 64))
            menu = pystray.Menu(pystray.MenuItem(labels[0], action('open'), default=True),
                                pystray.MenuItem(labels[1], action('recovery')),
                                pystray.Menu.SEPARATOR,
                                pystray.MenuItem(labels[2], action('quit')))
            self.icon = pystray.Icon('libreged-ng', image, 'LibreGED NG', menu)
            def setup(icon):
                try:
                    if not self.cancelled.is_set():
                        icon.visible = True
                        # Shell_NotifyIconGetRect confirms registration, including
                        # the overflow area. If unavailable, keep controls visible.
                        registered = False
                        for _ in range(10):
                            if self.cancelled.is_set(): break
                            if self._registered(icon):
                                registered = True
                                break
                            self.cancelled.wait(.2)
                        if registered and not self.cancelled.is_set():
                            self.events.put(('tray-ready', 'win32'))
                            threading.Thread(target=self._monitor, args=(icon,), daemon=True).start()
                        else:
                            self.cancelled.set()
                except Exception:
                    self.cancelled.set()
                finally:
                    self.ready.set()
                    if self.cancelled.is_set():
                        self.stop()
            if not self.cancelled.is_set():
                self.icon.run(setup=setup)
        except Exception:
            pass
        finally:
            self.events.put(('tray-lost', None))

    @staticmethod
    def _registered(icon):
        import ctypes
        from ctypes import wintypes
        class Identifier(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('hWnd', wintypes.HWND),
                        ('uID', wintypes.UINT), ('guidItem', ctypes.c_byte * 16)]
        ident = Identifier(ctypes.sizeof(Identifier), icon._hwnd, id(icon) & 0xffffffff)
        rect = wintypes.RECT()
        func = ctypes.windll.shell32.Shell_NotifyIconGetRect
        func.argtypes = [ctypes.POINTER(Identifier), ctypes.POINTER(wintypes.RECT)]
        func.restype = ctypes.c_long
        return func(ctypes.byref(ident), ctypes.byref(rect)) == 0

    def _monitor(self, icon):
        misses = 0
        while not self.cancelled.wait(2):
            try:
                misses = 0 if self._registered(icon) else misses + 1
            except Exception:
                misses += 1
            if misses >= 3:
                self.events.put(('tray-lost', None))
                self.stop()
                return

    def stop(self):
        self.cancelled.set()
        with self.lock:
            if not self.ready.is_set() or self.stop_started or self.icon is None:
                return
            self.stop_started = True
        # Pystray may join its setup thread: don't block Tk or that thread.
        threading.Thread(target=self.icon.stop, daemon=True).start()
