"""Per-user activation on Darwin, with a private socket directory and flock.
A stale socket is only removed by the process holding its separate lock.
"""
import fcntl
import hashlib
import os
import socket
import stat
import time
from pathlib import Path
from runtime_profile import installed_data
from desktop_ipc import DesktopChannel


class MacDesktopChannel(DesktopChannel):
    def __init__(self, data, events):
        super().__init__(data, events)
        folder = Path('/tmp')/('libreged-ng-ipc-'+str(os.getuid()))
        folder.mkdir(mode=0o700, exist_ok=True)
        st=folder.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077:
            raise PermissionError('Unsafe desktop IPC directory')
        digest=hashlib.sha256(os.fsencode(Path(data or installed_data()).expanduser().resolve())).hexdigest()[:32]
        self.address=str(folder/(digest+'.sock'))
        self.lock_path=folder/(digest+'.lock')
        self.lock_fd=None
        self.primary=False

    @staticmethod
    def _same_user(connection):
        # Socket and lock live in an owner-only directory, checked above.
        # No public TCP socket and no cross-user accessibility.
        return True

    def claim(self, show=False):
        self.lock_fd=os.open(self.lock_path, os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.lock_fd); self.lock_fd=None
            deadline=time.monotonic()+3
            while True:
                try:
                    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as peer:
                        peer.settimeout(.75); peer.connect(self.address)
                        peer.sendall(b'SHOW\n' if show else b'OPEN\n'); peer.shutdown(socket.SHUT_WR)
                        if peer.recv(16)==b'OK\n': return False
                        raise RuntimeError('Desktop activation not acknowledged')
                except (ConnectionRefusedError,FileNotFoundError):
                    if time.monotonic()>=deadline: raise RuntimeError('Existing desktop controller not reachable')
                    time.sleep(.05)
        self.primary=True
        path=Path(self.address)
        if path.exists() or path.is_symlink():
            if not stat.S_ISSOCK(path.lstat().st_mode): raise PermissionError('Unexpected desktop socket path')
            path.unlink()
        return super().claim(show)

    def close(self):
        try:
            super().close()
            if self.primary:
                path=Path(self.address)
                if path.exists() and stat.S_ISSOCK(path.lstat().st_mode): path.unlink()
        finally:
            if self.lock_fd is not None:
                os.close(self.lock_fd); self.lock_fd=None
            self.primary=False
