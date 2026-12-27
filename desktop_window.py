"""Optional single application window on Linux X11 or Windows, using an installed Chromium.

No remote debugging, embedded browser or security overrides. The browser has a
private profile and a profile-specific WM_CLASS. Never activate arbitrary tabs.
"""
import hashlib
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

from browser_launch import open_browser
from distribution_runtime import external_environment

BROWSERS = ('chromium', 'chromium-browser', 'google-chrome-stable', 'google-chrome',
            'brave-browser', 'brave-browser-stable', 'microsoft-edge-stable', 'microsoft-edge',
            'vivaldi-stable', 'vivaldi', 'vivaldi-snapshot')


def local_url(url):
    p = urlsplit(url)
    return p.scheme == 'http' and p.hostname == '127.0.0.1' and not p.username and not p.password


def owns_private_browser(pid, profile, *, proc_root=Path('/proc')):
    """Fallback when a Chromium derivative ignores --class.

    Only an owned process started with this exact private browser profile and
    a local app URL is eligible. Never match the normal browser by title.
    """
    try:
        pid = int(pid)
        if pid <= 0:
            return False
        proc = proc_root / str(pid)
        if proc.stat().st_uid != os.getuid():
            return False
        args = [arg for arg in (proc / 'cmdline').read_bytes().split(b'\0') if arg]
        flag = b'--user-data-dir=' + os.fsencode(profile)
        if flag in args and any(arg.startswith(b'--app=') and local_url(os.fsdecode(arg[6:]))
                                for arg in args):
            return True
        # Some Debian Chromium builds rewrite argv as one space-separated
        # process title. Require the exact profile followed by our next two
        # launch flags, not a substring or a window title. This also handles
        # spaces in the profile path and rejects similarly named profiles.
        if len(args) == 1:
            prefix, sep, _ = args[0].partition(b' ' + flag + b' --ozone-platform=x11 --no-first-run')
            if sep:
                return any(local_url(os.fsdecode(m.group(1))) for m in
                           re.finditer(rb'(?:^| )--app=([^ ]+)(?= |$)', prefix))
        return False
    except (OSError, ValueError, TypeError):
        return False


class X11Windows:
    def __init__(self, window_class, profile=None):
        self.window_class = window_class.lower()
        self.profile = profile

    def _connection(self):
        from Xlib import display
        return display.Display()

    def supported(self):
        try:
            from Xlib import X
            d = self._connection()
            try:
                root = d.screen().root
                atom = d.intern_atom('_NET_SUPPORTING_WM_CHECK', only_if_exists=True)
                return bool(atom and root.get_full_property(atom, X.AnyPropertyType))
            finally:
                d.close()
        except Exception:
            return False

    def _matching(self, d):
        from Xlib import X
        root = d.screen().root
        prop = root.get_full_property(d.intern_atom('_NET_CLIENT_LIST'), X.AnyPropertyType)
        result = []
        private = []
        for wid in prop.value if prop is not None else ():
            try:
                w = d.create_resource_object('window', int(wid))
                classes = w.get_wm_class() or ()
                if any(c.lower() == self.window_class for c in classes):
                    result.append(w)
                    continue
                if self.profile is None:
                    continue
                pid = w.get_full_property(d.intern_atom('_NET_WM_PID'), X.AnyPropertyType)
                if pid is None or not len(pid.value):
                    continue
                kind = w.get_full_property(d.intern_atom('_NET_WM_WINDOW_TYPE'), X.AnyPropertyType)
                normal = d.intern_atom('_NET_WM_WINDOW_TYPE_NORMAL')
                if kind is not None and len(kind.value) and normal not in kind.value:
                    continue
                if owns_private_browser(pid.value[0], self.profile):
                    private.append(w)
            except Exception:
                continue
        return result or private

    def count(self):
        d = self._connection()
        try:
            return len(self._matching(d))
        finally:
            d.close()

    def focus(self):
        from Xlib import X, protocol
        d = self._connection()
        try:
            matches = self._matching(d)
            if not matches:
                return False
            root = d.screen().root
            # EWMH request: the WM decides how to unminimize/switch desktops.
            event = protocol.event.ClientMessage(window=matches[-1],
                client_type=d.intern_atom('_NET_ACTIVE_WINDOW'), data=(32, [2, X.CurrentTime, 0, 0, 0]))
            root.send_event(event, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            d.sync()
            return True
        finally:
            d.close()

    def close(self):
        from Xlib import X, protocol
        d = self._connection()
        try:
            root = d.screen().root
            for w in self._matching(d):
                event = protocol.event.ClientMessage(window=w,
                    client_type=d.intern_atom('_NET_CLOSE_WINDOW'), data=(32, [X.CurrentTime, 2, 0, 0, 0]))
                root.send_event(event, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            d.sync()
        finally:
            d.close()


class DesktopWindow:
    def __init__(self, data=None, force_browser=False, *, clock=time.monotonic):
        from runtime_profile import installed_data
        self.data = Path(data or installed_data()).expanduser().resolve()
        self.window_class = 'libreged-ng-' + hashlib.sha256(os.fsencode(self.data)).hexdigest()[:20]
        self.profile = self.data / 'desktop-browser'
        self.windows = X11Windows(self.window_class, self.profile)
        self.clock = clock
        self.browser = None
        self.process = None
        self.url = None
        self.pending = None
        self.deadline = 0
        self.closing = False
        self.seen = False
        self.failed = False
        self.next_poll = 0
        self.fallback_url = None
        # Native Wayland activation is not implemented. Report why the
        # application window is unavailable instead of silently assuming X11.
        if force_browser:
            self.reason = 'browser-forced'
        elif sys.platform == 'win32':
            from desktop_windows import WindowsWindows, browser_candidates
            self.windows = WindowsWindows(self.profile)
            if self.windows.supported():
                self.browser = next(browser_candidates(), None)
                self.reason = 'app' if self.browser else 'no-compatible-browser'
            else:
                self.reason = 'win32-window-manager-unavailable'
        elif sys.platform != 'linux':
            self.reason = 'platform-not-supported'
        elif os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland' or os.environ.get('WAYLAND_DISPLAY'):
            self.reason = 'wayland-not-supported'
        elif not os.environ.get('DISPLAY'):
            self.reason = 'no-x11-display'
        elif not self.windows.supported():
            self.reason = 'no-ewmh-window-manager'
        else:
            self.browser = next((p for name in BROWSERS if (p := shutil.which(name))), None)
            self.reason = 'app' if self.browser else 'no-compatible-browser'

    def diagnostic(self):
        return {'mode': 'application' if self.browser else 'browser',
                'reason': self.reason, 'browser': self.browser,
                'session': os.environ.get('XDG_SESSION_TYPE') or 'unknown',
                'x11_display': bool(os.environ.get('DISPLAY')),
                'wayland_display': bool(os.environ.get('WAYLAND_DISPLAY'))}

    def _prepare_profile(self):
        self.profile.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.profile.is_symlink() or not self.profile.is_dir():
            raise PermissionError('Invalid private desktop browser profile')
        if os.name != 'nt':
            if self.profile.stat().st_uid != os.getuid():
                raise PermissionError('Invalid private desktop browser profile')
            self.profile.chmod(0o700)
        elif self.profile.is_junction():
            raise PermissionError('Invalid private desktop browser profile junction')

    def _launch(self, url):
        self._prepare_profile()
        platform_flags = ['--class=' + self.window_class, '--ozone-platform=x11'] if sys.platform == 'linux' else []
        # Preserve the Linux flag order: its /proc fallback recognizes it.
        if sys.platform == 'linux':
            platform_flags = [platform_flags[0], '--user-data-dir=' + str(self.profile), platform_flags[1]]
        else:
            platform_flags = ['--user-data-dir=' + str(self.profile)]
        self.process = subprocess.Popen([self.browser, '--app=' + url,
            *platform_flags, '--no-first-run', '--no-default-browser-check',
            '--disable-background-mode', '--disable-background-networking', '--disable-sync',
            '--disable-extensions'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True, env=external_environment())
        self.url = url
        self.seen = False
        self.deadline = self.clock() + 20

    def _running(self):
        return self.process is not None and self.process.poll() is None

    def request(self, url, *, manual=False):
        """Activate, or schedule a single launch. Return mode for the controller."""
        if not self.browser or not local_url(url):
            if self.url is not None and self.browser:
                self.close()
                self.url = None
            # A normal browser cannot reliably focus or identify an existing
            # tab. For local mode, open once automatically; further automatic
            # requests show the controller, never silently multiply tabs.
            if local_url(url) and self.fallback_url == url and not manual:
                return 'browser-existing'
            if not open_browser(url):
                return 'error'
            self.fallback_url = url if local_url(url) else None
            return 'browser'
        if self.failed:
            return 'error'
        try:
            count = self.windows.count()
            if self.url == url and count and not self.closing:
                self.seen = True
                self.windows.focus()
                return 'app'
            if self.url != url and (count or self._running()) and not self.closing:
                # Setup -> library, or a stale window from a previous controller.
                self.windows.close()
                self.closing = True
                self.deadline = self.clock() + 20
            if (self.closing or self._running() or count or
                    (self.url == url and not self.seen and self.process is not None
                     and self.process.poll() == 0 and self.clock() < self.deadline)):
                self.pending = url
                return 'app'
            self.pending = None
            self._launch(url)
            return 'app'
        except Exception:
            self.failed = True
            return 'error'

    def tick(self):
        """Poll without blocking Tk. Never spawn another window on rapid clicks."""
        if not self.browser or self.failed or (self.url is None and self.pending is None):
            return None
        now = self.clock()
        if now < self.next_poll:
            return None
        self.next_poll = now + .25
        try:
            count = self.windows.count()
            if self.closing:
                if not count and not self._running():
                    self.closing = False
                    if self.pending:
                        url, self.pending = self.pending, None
                        self._launch(url)
                elif self.clock() > self.deadline:
                    self.failed = True
                    return 'error'
                elif count:
                    self.windows.close()
                return None
            if count:
                self.seen = True
                if self.pending:
                    self.pending = None
                    self.windows.focus()
                return None
            if self._running():
                # Once the window was seen, the browser may be winding down
                # after the user closed it. Wait instead of creating duplicates.
                if not self.seen and self.clock() > self.deadline:
                    self.failed = True
                    return 'error'
                return None
            if not self.seen and self.url is not None:
                # Some system launchers exit successfully before the actual
                # browser window appears. Give them the same bounded grace period.
                if self.process is not None and self.process.poll() == 0 and now < self.deadline:
                    return None
                self.failed = True
                return 'error'
            if self.pending:
                url, self.pending = self.pending, None
                self._launch(url)
        except Exception:
            self.failed = True
            return 'error'
        return None

    def close(self, *, wait=False):
        self.pending = None
        if self.browser:
            try:
                self.windows.close()
            except Exception:
                pass
        # Only our directly created, isolated browser process may be stopped.
        # Never kill a process discovered by its name or window class.
        if wait and self._running():
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    self.process.terminate()
                except ProcessLookupError:
                    pass
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    # No SIGKILL: let the browser finish its shutdown.
                    pass
