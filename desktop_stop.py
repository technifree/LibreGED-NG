"""Graceful stop from an owned desktop controller's inherited stdin pipe.
No external listening socket, no PID-based termination. EOF is also a stop.
"""
import os
import threading


def watch_parent(stream):
    event = threading.Event()
    fd = stream.fileno()
    def monitor():
        # Raw descriptor reads avoid leaving Python's buffered stdin locked by
        # a daemon thread if the engine exits due to an error or setup cancel.
        pending = b''
        try:
            while not event.is_set():
                chunk = os.read(fd, 128)
                if not chunk:
                    break
                pending += chunk
                while b'\n' in pending:
                    line, pending = pending.split(b'\n', 1)
                    if line.rstrip(b'\r') == b'QUIT':
                        return
                if len(pending) > 1024:
                    pending = b''
        except (OSError, ValueError):
            pass
        finally:
            event.set()
    threading.Thread(target=monitor, name='DesktopParent', daemon=True).start()
    return event
