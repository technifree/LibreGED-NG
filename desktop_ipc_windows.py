"""Per-user, per-profile Windows activation with kernel named objects.

Only OPEN and SHOW are representable. A session-local mutex serializes
controllers; two auto-reset events carry requests. The document lock remains
separate and also prevents concurrent access across Windows sessions.
"""
import hashlib
import os
from pathlib import Path
import threading
import time


class WindowsDesktopChannel:
    def __init__(self, data, events):
        from runtime_profile import installed_data
        import pywintypes
        import win32api
        import win32security
        import win32event
        self.api = win32event
        self.win_error = pywintypes.error
        self.events = events
        token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
        try:
            sid = win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])
        finally:
            token.Close()
        path = os.path.normcase(str(Path(data or installed_data()).expanduser().resolve()))
        digest = hashlib.sha256((sid + '\0' + path).encode('utf-8')).hexdigest()
        self.address = r'Local\LibreGED.NG.Desktop.v1.' + digest
        self.security = pywintypes.SECURITY_ATTRIBUTES()
        self.security.SECURITY_DESCRIPTOR = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
            f'D:P(A;;GA;;;{sid})(A;;GA;;;SY)', win32security.SDDL_REVISION_1)
        self.mutex = None
        self.handles = []
        self.closed = threading.Event()
        self.thread = None
        self.primary = False

    def claim(self, show=False):
        api = self.api
        self.mutex = api.CreateMutex(self.security, False, self.address + '.owner')
        deadline = time.monotonic() + 3
        while True:
            result = api.WaitForSingleObject(self.mutex, 0)
            if result in (api.WAIT_OBJECT_0, api.WAIT_ABANDONED):
                self.primary = True
                try:
                    for action in ('open', 'show'):
                        self.handles.append(api.CreateEvent(self.security, False, False, self.address + '.' + action))
                    self.thread = threading.Thread(target=self._serve, daemon=True)
                    self.thread.start()
                    return True
                except BaseException:
                    self.close()
                    raise
            if result != api.WAIT_TIMEOUT:
                raise RuntimeError('Unexpected desktop mutex result')
            try:
                peer = api.OpenEvent(0x0002, False, self.address + ('.show' if show else '.open'))  # EVENT_MODIFY_STATE
                try:
                    api.SetEvent(peer)
                finally:
                    peer.Close()
                return False
            except (OSError, self.win_error) as exc:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Existing Windows controller not reachable') from exc
                time.sleep(.05)

    def _serve(self):
        while not self.closed.is_set():
            result = self.api.WaitForMultipleObjects(self.handles, False, 200)
            index = result - self.api.WAIT_OBJECT_0
            if index in (0, 1) and not self.closed.is_set():
                self.events.put(('desktop-activate', ('open', 'show')[index]))
            elif result != self.api.WAIT_TIMEOUT:
                break

    def close(self):
        self.closed.set()
        if self.thread:
            self.thread.join()
            self.thread = None
        for handle in self.handles:
            handle.Close()
        self.handles.clear()
        if self.mutex is not None:
            if self.primary:
                self.api.ReleaseMutex(self.mutex)
                self.primary = False
            self.mutex.Close()
            self.mutex = None
