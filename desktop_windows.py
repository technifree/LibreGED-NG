"""Windows-only desktop integration. Imports native dependencies lazily.

The normal browser is never selected by its title. Only windows owned by
this user's exact isolated Chromium profile and loopback app launch qualify.
"""
import os
from pathlib import Path
import shutil
import sys

# Name shared with Inno Setup AppMutex. This is a presence guard, not a lock.
INSTALL_MUTEX = r'Local\LibreGED.NG.Running.v1'
BROWSER_PATHS = (
    ('msedge.exe', 'Microsoft/Edge/Application/msedge.exe'),
    ('chrome.exe', 'Google/Chrome/Application/chrome.exe'),
    ('vivaldi.exe', 'Vivaldi/Application/vivaldi.exe'),
    ('brave.exe', 'BraveSoftware/Brave-Browser/Application/brave.exe'),
    ('chromium.exe', 'Chromium/Application/chrome.exe'),
)


def browser_candidates():
    """Registry App Paths + standard installations; no shell or downloads."""
    import winreg
    seen = set()
    for exe, relative in BROWSER_PATHS:
        candidates = []
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, r'Software\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + exe,
                                        0, winreg.KEY_READ | view) as key:
                        value, _ = winreg.QueryValueEx(key, None)
                        if isinstance(value, str):
                            candidates.append(os.path.expandvars(value.strip('"')))
                except OSError:
                    pass
        for folder in ('LOCALAPPDATA', 'ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)'):
            if os.environ.get(folder):
                candidates.append(str(Path(os.environ[folder]) / relative))
        found = shutil.which(exe)
        if found:
            candidates.append(found)
        for value in candidates:
            path = Path(value)
            if not path.is_absolute() or path.suffix.casefold() != '.exe' or not path.is_file():
                continue
            key = os.path.normcase(os.path.abspath(path))
            if key not in seen:
                seen.add(key)
                yield str(path)


def same_profile_args(args, profile):
    from desktop_window import local_url
    norm = lambda value: os.path.normcase(os.path.abspath(value))
    profiles = [arg.split('=', 1)[1] for arg in args if arg.startswith('--user-data-dir=')]
    apps = [arg.split('=', 1)[1] for arg in args if arg.startswith('--app=')]
    return (len(profiles) == 1 and norm(profiles[0]) == norm(profile)
            and len(apps) == 1 and local_url(apps[0])
            and not any(arg.startswith('--type=') for arg in args))


class WindowsWindows:
    def __init__(self, profile):
        self.profile = profile

    def supported(self):
        try:
            import psutil
            import win32gui
            import win32process  # noqa: F401
            return bool(win32gui.GetDesktopWindow() and psutil.Process().username())
        except Exception:
            return False

    def _matching(self):
        import psutil
        import pywintypes
        import win32con
        import win32gui
        import win32process
        user = psutil.Process().username().casefold()
        found = []
        def visit(hwnd, _):
            try:
                if not win32gui.IsWindowVisible(hwnd) or win32gui.GetWindow(hwnd, win32con.GW_OWNER):
                    return True
                if win32gui.GetClassName(hwnd) != 'Chrome_WidgetWin_1':
                    return True
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc = psutil.Process(pid)
                if proc.username().casefold() == user and same_profile_args(proc.cmdline(), self.profile):
                    found.append(hwnd)
            except (OSError, psutil.Error, pywintypes.error):
                pass
            return True
        win32gui.EnumWindows(visit, None)
        return found

    def count(self):
        return len(self._matching())

    def focus(self):
        import win32con
        import win32gui
        matches = self._matching()
        if not matches:
            return False
        hwnd = matches[-1]
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            # Windows can legitimately deny stealing focus; never create a new
            # window to bypass that rule. Request attention on the taskbar.
            pass
        if win32gui.GetForegroundWindow() != hwnd:
            win32gui.FlashWindow(hwnd, True)
        return True

    def close(self):
        import win32con
        import win32gui
        import pywintypes
        for hwnd in self._matching():
            try:
                win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            except (OSError, pywintypes.error):
                pass


def install_guard():
    """Retain handle for the entire lifetime of every installed program."""
    import win32event
    return win32event.CreateMutex(None, False, INSTALL_MUTEX)
