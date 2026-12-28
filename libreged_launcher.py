#!/usr/bin/env python3
"""Single distribution entry point; no shell or interpreter lookup when frozen."""
import json
import sys
import os
from pathlib import Path


def self_check():
    import sqlite3
    import cryptography
    import ssl
    import tkinter
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from server import APP_VERSION, BASE
    from distribution_runtime import frozen
    from companion import companion
    from sauvegarde_gui import run  # noqa: F401
    from desktop_launcher import engine_command  # noqa: F401
    required = ('web/index.html', 'web/app.js', 'web/setup.html',
                'web/manifest.webmanifest', 'companion/LibreGED_Companion_v0.5.3.zip')
    missing = [name for name in required if not (BASE / name).is_file()]
    if missing:
        raise RuntimeError('Missing distribution resources: ' + ', '.join(missing))
    key = AESGCM.generate_key(bit_length=256)
    cipher = AESGCM(key)
    nonce = b'\x00' * 12  # single use with a freshly generated test key
    assert cipher.decrypt(nonce, cipher.encrypt(nonce, b'LibreGED', None), None) == b'LibreGED'
    with __import__('contextlib').closing(sqlite3.connect(':memory:')) as db:
        assert db.execute('select 1').fetchone() == (1,)
    import importlib.util
    tray_modules = sys.platform == 'linux' and all(importlib.util.find_spec(m) is not None for m in ('pystray', 'PIL', 'Xlib'))
    native_tray_modules = sys.platform == 'linux' and importlib.util.find_spec('dbus_next') is not None
    if native_tray_modules:
        from dbus_next.aio import MessageBus  # noqa: F401
        from desktop_native_tray import interfaces
        interfaces(__import__('queue').Queue(), BASE / 'web/assets/pwa-192.png', True)
    if tray_modules:
        import Xlib.display  # no connection to an X server needed here
        from PIL import Image
        with Image.open(BASE / 'web/assets/pwa-192.png') as image:
            assert image.size == (192, 192)
    win32_modules = False
    if sys.platform == 'win32':
        import win32gui, win32event, win32security, win32process, psutil, servicemanager, win32serviceutil  # noqa: F401
        import pystray._win32  # noqa: F401
        from PIL import Image
        with Image.open(BASE / 'web/assets/pwa-192.png') as image:
            assert image.size == (192, 192)
        win32_modules = True
    print(json.dumps({'version': APP_VERSION, 'frozen': frozen(), 'sqlite': sqlite3.sqlite_version,
                      'tls': ssl.OPENSSL_VERSION, 'tk': tkinter.TkVersion,
                      'companion': companion.VERSION, 'python': sys.version.split()[0],
                      'cryptography': cryptography.__version__, 'crypto': True, 'resources': True, 'tray_modules': tray_modules, 'native_tray_modules': native_tray_modules, 'win32_modules': win32_modules}))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == '--server-config':
        from server import WEB
        from server_service import cli
        return cli(args[1:], WEB)
    if args and args[0] == '--windows-service':
        from windows_server_service import dispatch
        return dispatch(args[1:])
    if args and args[0] == '--windows-service-admin':
        from windows_server_service import admin
        return admin(args[1:])
    guard = None
    if sys.platform == 'win32':
        # The windowed executable shares the frozen runtime but the engine
        # always uses the console sibling with redirected streams.
        if getattr(sys, 'frozen', False) and Path(sys.executable).name.casefold() == 'libreged.exe':
            for name in ('stdout', 'stderr'):
                if getattr(sys, name) is None:
                    setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
            if not args: args = ['--desktop']
            if args[0] not in ('--desktop', '--recovery'):
                raise ValueError('Use LibreGED-NG.exe for command-line operations')
        if '--desktop-pipe' in args and sys.stdout is not None:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
        if args not in (['--self-check'], ['--version'], ['--desktop-diagnostic']):
            from desktop_windows import install_guard
            guard = install_guard()  # handle held until main returns
    if args == ['--self-check']:
        self_check()
        return 0
    if args == ['--desktop-diagnostic']:
        from desktop_window import DesktopWindow
        print(json.dumps(DesktopWindow().diagnostic(), ensure_ascii=False))
        return 0
    if args == ['--version']:
        from server import APP_VERSION
        print(APP_VERSION)
        return 0
    # For frozen portable archives the marker sits beside the executable (or
    # the outer AppImage/.app), never inside a read-only runtime.
    if sys.platform == 'darwin' and getattr(sys, 'frozen', False) and not args:
        args = ['--desktop']
    if not args or args[0] != '--companion':
        from portable_mode import executable_base
        try:
            portable = executable_base()
        except (OSError, ValueError) as exc:
            if args and args[0] in ('--desktop','--recovery'):
                from tkinter import messagebox
                messagebox.showerror('LibreGED NG', str(exc))
                return 1
            raise
        if portable is not None and not any(a == '--data' or a.startswith('--data=') for a in args):
            args += ['--data', str(portable/'Data')]
    if args and args[0] == '--desktop':
        from desktop_launcher import run
        return run(args[1:])
    if args and args[0] == '--companion':
        from companion.companion import main as companion_main
        return companion_main(args[1:])
    if args and args[0] == '--recovery':
        # GUI only: avoid defaulting to mutable paths inside the bundle.
        import argparse
        parser = argparse.ArgumentParser(description='LibreGED NG : Récupération / Recovery')
        parser.add_argument('--data')
        options = parser.parse_args(args[1:])
        from sauvegarde_gui import run
        run(options.data)
        return 0
    from server import main as server_main
    old = sys.argv
    try:
        sys.argv = [old[0], '--installed', *args]
        server_main()
    finally:
        sys.argv = old
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
