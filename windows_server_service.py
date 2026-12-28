"""Native SCM entry point for the frozen console executable (no desktop session)."""
import argparse
import os
import sys
import threading
from pathlib import Path

SERVICE_NAME = 'LibreGEDNGServer'


def service_arguments(data):
    p = Path(data)
    if not p.is_absolute():
        raise ValueError('Absolute server profile path required')
    return ['--installed', '--server-service', '--data', str(p)]


def dispatch(argv):
    parser = argparse.ArgumentParser(description='LibreGED NG Windows SCM host')
    parser.add_argument('--data', required=True)
    opts = parser.parse_args(argv)
    args = service_arguments(opts.data)
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False) or Path(sys.executable).name.casefold() != 'libreged-ng.exe':
        parser.error('Windows frozen console executable required')
    from portable_mode import executable_base
    if executable_base() is not None:
        parser.error('Portable edition cannot be registered as a service')
    import servicemanager
    import win32service
    import win32serviceutil

    class Service(win32serviceutil.ServiceFramework):
        _svc_name_ = SERVICE_NAME
        _svc_display_name_ = 'LibreGED NG Server'

        def __init__(self, scm_args):
            super().__init__(scm_args)
            self.stop_event = threading.Event()

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=180000)
            self.stop_event.set()

        SvcShutdown = SvcStop

        def SvcDoRun(self):
            from server import main
            # Session zero may have no console handles. Persistent engine logs
            # remain in the profile; failures are reported to the event log.
            for name in ('stdout', 'stderr'):
                setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
            try:
                import ctypes
                if ctypes.windll.shell32.IsUserAnAdmin():
                    raise RuntimeError('Administrative service account forbidden')
                main(args, service_stop_event=self.stop_event)
            except BaseException as exc:
                servicemanager.LogErrorMsg('LibreGED NG Server: ' + str(exc))
                raise RuntimeError('LibreGED NG Server failed') from exc

    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(Service)
    servicemanager.StartServiceCtrlDispatcher()
    return 0


def admin(argv):
    """Explicit, elevated service management; never elevate or overwrite silently."""
    import subprocess
    import time
    parser = argparse.ArgumentParser(description='LibreGED NG Windows Server administration')
    parser.add_argument('action', choices=['install', 'start', 'stop', 'restart', 'status', 'enable', 'disable', 'remove'])
    parser.add_argument('--data')
    opts = parser.parse_args(argv)
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False) or Path(sys.executable).name.casefold() != 'libreged-ng.exe':
        parser.error('Windows frozen console executable required')
    import win32service as scm
    import ctypes
    if not ctypes.windll.shell32.IsUserAnAdmin():
        parser.error('Open PowerShell as administrator / Ouvrir PowerShell en administrateur')
    exe = Path(sys.executable).resolve()
    # The per-user Desktop installation is never suitable for a system service.
    # The administrator must create this directory with inherited Program Files ACLs.
    expected = (Path(os.environ['ProgramFiles']) / 'LibreGED NG Server' / 'LibreGED-NG.exe').resolve()
    if exe != expected:
        parser.error('Use the dedicated administrator-managed Program Files/LibreGED NG Server folder')
    prefix = subprocess.list2cmdline([str(exe), '--windows-service', '--data']) + ' '
    manager = scm.OpenSCManager(None, None, scm.SC_MANAGER_CONNECT | (scm.SC_MANAGER_CREATE_SERVICE if opts.action == 'install' else 0))
    handle = None
    try:
        if opts.action == 'install':
            if not opts.data:
                parser.error('--data required')
            data = Path(service_arguments(opts.data)[-1]).resolve(strict=True)
            from server import WEB
            from server_service import check
            from portable_mode import executable_base
            if executable_base() is not None:
                parser.error('Portable edition cannot be registered as a service')
            check(data, WEB)
            image = prefix + subprocess.list2cmdline([str(data)])
            handle = scm.CreateService(manager, SERVICE_NAME, 'LibreGED NG Server', scm.SERVICE_ALL_ACCESS,
                scm.SERVICE_WIN32_OWN_PROCESS, scm.SERVICE_DEMAND_START, scm.SERVICE_ERROR_NORMAL,
                image, None, 0, None, r'NT AUTHORITY\LocalService', None)
            print('Service installed (manual startup) / Service installé (démarrage manuel)')
            return 0
        handle = scm.OpenService(manager, SERVICE_NAME, scm.SERVICE_ALL_ACCESS)
        config = scm.QueryServiceConfig(handle)
        if not config[3].casefold().startswith(prefix.casefold()):
            raise ValueError('Existing service points to a different executable; refusing')

        def state():
            return scm.QueryServiceStatus(handle)[1]

        def wait(target):
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                current = state()
                if current == target:
                    return
                if target == scm.SERVICE_RUNNING and current == scm.SERVICE_STOPPED:
                    raise RuntimeError('Service stopped during startup; inspect Windows event log')
                time.sleep(.25)
            raise RuntimeError('Service transition timed out')

        if opts.action in ('stop', 'restart') and state() != scm.SERVICE_STOPPED:
            if state() != scm.SERVICE_STOP_PENDING:
                scm.ControlService(handle, scm.SERVICE_CONTROL_STOP)
            wait(scm.SERVICE_STOPPED)
        if opts.action in ('start', 'restart') and state() != scm.SERVICE_RUNNING:
            if state() != scm.SERVICE_START_PENDING:
                scm.StartService(handle, [])
            wait(scm.SERVICE_RUNNING)
        if opts.action in ('enable', 'disable'):
            start = scm.SERVICE_AUTO_START if opts.action == 'enable' else scm.SERVICE_DEMAND_START
            scm.ChangeServiceConfig(handle, scm.SERVICE_NO_CHANGE, start, scm.SERVICE_NO_CHANGE,
                None, None, 0, None, None, None, None)
        if opts.action == 'remove':
            if state() != scm.SERVICE_STOPPED:
                raise RuntimeError('Stop the service before removal')
            scm.DeleteService(handle)
            print('Service removed; data retained / Service supprimé ; données conservées')
        else:
            print('SCM state:', state())
        return 0
    finally:
        if handle is not None:
            scm.CloseServiceHandle(handle)
        scm.CloseServiceHandle(manager)
