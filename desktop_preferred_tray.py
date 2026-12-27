"""Prefer the desktop's native DBus menu, then a confirmed XEmbed icon."""
import queue
import threading
import time
from desktop_native_tray import NativeTray
from desktop_tray import Tray as XEmbedTray


class Tray:
    def __init__(self, events, image_path, french):
        self.events, self.image_path, self.french = events, image_path, french
        self.cancelled = threading.Event()
        self.backend = None
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True

    def _run(self):
        try:
            for factory, timeout in ((NativeTray, 12), (XEmbedTray, 6)):
                if self.cancelled.is_set(): return
                messages = queue.Queue()
                backend = factory(messages, self.image_path, self.french)
                self.backend = backend
                ready = False
                try:
                    if not backend.start(): continue
                    deadline = time.monotonic() + timeout
                    while not self.cancelled.is_set():
                        if not ready and time.monotonic() > deadline: break
                        try: kind, value = messages.get(timeout=.1)
                        except queue.Empty: continue
                        if kind == 'tray-lost': break
                        if kind == 'tray-ready':
                            ready = True
                            self.events.put((kind, 'native' if factory is NativeTray else 'xembed'))
                        elif ready and kind == 'tray-action':
                            self.events.put((kind, value))
                except Exception:
                    pass
                finally:
                    backend.stop()
                # If an active panel disappears, make the controller visible.
                # Do not silently hide it again on a different backend.
                if ready: break
        finally:
            if not self.cancelled.is_set():
                self.events.put(('tray-lost', None))

    def stop(self):
        self.cancelled.set()
        if self.backend is not None:
            self.backend.stop()
