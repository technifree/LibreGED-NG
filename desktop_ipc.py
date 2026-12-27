"""Linux per-user, per-profile desktop activation. No URL or remote command accepted.
The engine's existing ProfileLock remains the authority for access to documents.
"""
import errno
import hashlib
import os
import socket
import struct
import sys
import threading
import time
from pathlib import Path


class DesktopChannel:
    def __init__(self, data, events):
        self.events = events
        self.listener = None
        self.thread = None
        self.closed = threading.Event()
        self.address = None
        if sys.platform == 'linux':
            from runtime_profile import installed_data
            profile = Path(data or installed_data()).expanduser().resolve()
            digest = hashlib.sha256(os.fsencode(profile)).hexdigest()
            # Abstract Linux socket: no stale file, no path length limitation.
            self.address = '\0libreged.desktop.v1.' + str(os.getuid()) + '.' + digest

    @staticmethod
    def _same_user(connection):
        credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i'))
        return struct.unpack('3i', credentials)[1] == os.getuid()

    def claim(self, show=False):
        """True: primary controller; False: existing controller acknowledged activation."""
        if self.address is None:
            return True
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            listener.bind(self.address)
        except OSError as exc:
            listener.close()
            if exc.errno != errno.EADDRINUSE:
                raise
            # Another controller may have bound just before listen().
            deadline = time.monotonic() + 2
            while True:
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
                        peer.settimeout(.75)
                        peer.connect(self.address)
                        if not self._same_user(peer):
                            raise PermissionError('Desktop activation peer has a different user')
                        peer.sendall(b'SHOW\n' if show else b'OPEN\n')
                        peer.shutdown(socket.SHUT_WR)
                        if peer.recv(16) == b'OK\n':
                            return False
                        raise RuntimeError('Desktop activation not acknowledged')
                except (ConnectionRefusedError, FileNotFoundError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError('Existing desktop controller not reachable') from exc
                    time.sleep(.05)
        try:
            listener.listen(8)
            listener.settimeout(.25)
            self.listener = listener
            self.thread = threading.Thread(target=self._serve, daemon=True)
            self.thread.start()
        except BaseException:
            listener.close()
            self.listener = None
            raise
        return True

    def _serve(self):
        while not self.closed.is_set():
            try:
                peer, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with peer:
                try:
                    peer.settimeout(.5)
                    if not self._same_user(peer):
                        continue
                    # Bounded protocol. Only same-user activation, never shutdown or URLs.
                    command = b''
                    while len(command) < 16:
                        chunk = peer.recv(16 - len(command))
                        if not chunk:
                            break
                        command += chunk
                    if command not in (b'OPEN\n', b'SHOW\n'):
                        continue
                    self.events.put(('desktop-activate', 'show' if command == b'SHOW\n' else 'open'))
                    peer.sendall(b'OK\n')
                except OSError:
                    continue

    def close(self):
        self.closed.set()
        if self.listener is not None:
            self.listener.close()
        if self.thread is not None:
            self.thread.join(timeout=1)
