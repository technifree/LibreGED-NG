"""Small graphical controller for the desktop distribution.

The child owns the existing profile lock and runs the normal server. The
controller never kills a process it did not create or writes profile state.
"""
import argparse
import locale
import os
import queue
import signal
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit
from distribution_runtime import frozen, console_executable, hidden_process_options


def engine_command(args):
    prefix = [console_executable()] if frozen() else [sys.executable, str(Path(__file__).with_name('libreged_launcher.py'))]
    return prefix + args


def request_engine_stop(child, use_pipe):
    if child.poll() is not None:
        return
    if use_pipe:
        # Windows Popen.terminate is TerminateProcess, not graceful SIGTERM.
        # A private inherited stdin pipe carries the only stop request.
        if child.stdin is not None and not child.stdin.closed:
            try:
                child.stdin.write('QUIT\n')
                child.stdin.flush()
            except (OSError, ValueError):
                pass
            finally:
                try: child.stdin.close()
                except OSError: pass
    else:
        try: child.send_signal(signal.SIGTERM)
        except ProcessLookupError: pass


def run(argv=None):
    parser = argparse.ArgumentParser(description='LibreGED NG desktop')
    parser.add_argument('--data')
    parser.add_argument('--port', type=int)
    parser.add_argument('--browser', action='store_true', help='Use the regular system browser')
    parser.add_argument('--no-tray', action='store_true', help='Keep graphical controller visible')
    opts = parser.parse_args(argv)
    if sys.platform == 'darwin': opts.no_tray = True
    if sys.platform == 'win32':
        from desktop_ipc_windows import WindowsDesktopChannel as DesktopChannel
    elif sys.platform == 'darwin':
        from desktop_ipc_macos import MacDesktopChannel as DesktopChannel
    else:
        from desktop_ipc import DesktopChannel
    events = queue.Queue()
    channel = None
    try:
        try:
            channel = DesktopChannel(opts.data, events)
            if not channel.claim(show=opts.no_tray):
                return 0
        except Exception as exc:
            from tkinter import messagebox
            messagebox.showerror('LibreGED NG', 'Impossible de contacter le contrôleur existant. / Could not contact the existing controller.\n' + str(exc))
            return 1
        return _run_controller(opts, events)
    finally:
        if channel is not None:
            channel.close()


def _run_controller(opts, events):
    import tkinter as tk
    from companion import companion as ui
    from browser_launch import open_browser
    from desktop_window import DesktopWindow
    french = (locale.getlocale()[0] or '').lower().startswith('fr')
    def tr(fr, en): return fr if french else en
    root = tk.Tk()
    root.title('LibreGED NG')
    root.configure(bg=ui.PALETTE['bg'])
    root.resizable(False, False)
    root.geometry('530x245')
    try:
        root._logo = tk.PhotoImage(data=ui.LOGO_PNG)
        root.iconphoto(True, root._logo)
    except tk.TclError:
        pass
    card = ui._card(root, expand=True, padx=14, pady=14)
    ui._label(card, 'LibreGED NG', bold=True, size=17).pack(fill='x')
    status = tk.StringVar(value=tr('Démarrage de LibreGED…', 'Starting LibreGED…'))
    tk.Label(card, textvariable=status, anchor='w', justify='left', wraplength=400,
             bg=ui.PALETTE['surface'], fg=ui.PALETTE['muted']).pack(fill='x', pady=12)
    actions = ui._panel(card)
    actions.pack(fill='x', pady=6)
    args = ['--desktop-ui']
    use_pipe = sys.platform in ('win32','darwin')
    if use_pipe: args += ['--desktop-pipe']
    view = DesktopWindow(opts.data, force_browser=opts.browser)
    if opts.data is not None: args += ['--data', opts.data]
    if opts.port is not None: args += ['--port', str(opts.port)]
    child = None
    url = None
    stopping = False
    recover_requested = False
    recovering = False
    last_error = ''
    tray = None
    tray_active = False
    tray_checked = False
    force_visible = opts.no_tray
    finished = False
    signal_stop = threading.Event()
    if use_pipe:
        from desktop_tray_windows import Tray
    else:
        from desktop_preferred_tray import Tray
    from server import BASE
    def view_error():
        root.deiconify()
        root.lift()
        status.set(tr('Fenêtre applicative indisponible. Cliquez sur Ouvrir LibreGED pour utiliser le navigateur habituel.', 'Application window unavailable. Click Open LibreGED to use the regular browser.'))
    def open_library(manual=False):
        nonlocal force_visible
        if url and not stopping and not recovering and child is not None and child.poll() is None:
            if view.failed:
                if manual: open_browser(url)
                else: view_error()
            else:
                mode = view.request(url, manual=manual)
                if mode == 'error':
                    view_error()
                elif mode == 'browser-existing':
                    force_visible = True
                    root.deiconify()
                    root.lift()
                    status.set(tr('Fenêtre dédiée indisponible. Utilisez l’onglet déjà ouvert s’il existe. Le bouton Ouvrir permet d’en ouvrir un autre.', 'Dedicated window unavailable. Use the existing tab if it is still open. Open creates another tab.'))
    def finish():
        nonlocal finished
        if not finished:
            finished = True
            root.destroy()
    def stop():
        nonlocal stopping, tray_active
        if tray: tray.stop()
        view.close()
        if tray_active:
            tray_active = False
            root.deiconify()
        if child is None or child.poll() is not None:
            if recover_requested and not recovering: launch_recovery()
            else: finish()
            return
        if not stopping:
            stopping = True
            status.set(tr('Arrêt en cours… Les opérations en cours sont finalisées.', 'Stopping… Finishing current operations.'))
            open_button.configure(state='disabled')
            recovery_button.configure(state='disabled')
            stop_button.configure(state='disabled')
            request_engine_stop(child, use_pipe)
    def recover():
        nonlocal recover_requested
        if recovering or stopping: return
        recover_requested = True
        if child is None or child.poll() is not None:
            launch_recovery()
        else:
            stop()
    open_button = ui._button(actions, tr('Ouvrir LibreGED', 'Open LibreGED'), lambda: open_library(manual=True), primary=True, state='disabled')
    open_button.pack(side='left')
    stop_button = ui._button(actions, tr('Arrêter', 'Stop'), stop)
    stop_button.pack(side='right')
    recovery_button = ui._button(actions, tr('Récupération', 'Recovery'), recover)
    recovery_button.pack(side='right', padx=4)
    root.protocol('WM_DELETE_WINDOW', stop)
    def read_output(process):
        try:
            for line in process.stdout:
                if line.startswith('Desktop interface ready : '):
                    address = line.split(' : ', 1)[1].strip()
                    parsed = urlsplit(address)
                    if parsed.scheme in ('http', 'https') and parsed.hostname:
                        events.put(('url', address))
                elif line.startswith('Première configuration / First-time setup : '):
                    # Do not expose the setup capability in logs or controller text.
                    address = line.split(' : ', 1)[1].strip()
                    parsed = urlsplit(address)
                    if parsed.scheme == 'http' and parsed.hostname == '127.0.0.1':
                        events.put(('setup', address))
                elif line.startswith('LibreGED : '):
                    events.put(('error', line.strip()[:500]))
        finally:
            process.stdout.close()
    def launch_recovery():
        nonlocal child, recovering, stopping, recover_requested, last_error
        recovering = True
        stopping = False
        status.set(tr('Assistant de récupération ouvert.', 'Recovery assistant open.'))
        open_button.configure(state='disabled')
        recovery_button.configure(state='disabled')
        stop_button.configure(state='disabled')
        root.protocol('WM_DELETE_WINDOW', lambda: None)
        try:
            child = subprocess.Popen(engine_command(['--recovery'] + (['--data', opts.data] if opts.data else [])),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     **hidden_process_options())
        except OSError as exc:
            last_error = str(exc)
            recovering = recover_requested = False
            status.set(last_error)
            root.protocol('WM_DELETE_WINDOW', stop)
            recovery_button.configure(state='normal')
            stop_button.configure(state='normal')
            return
    def tick():
        nonlocal url, last_error, tray, tray_active, tray_checked, force_visible
        if finished: return
        if signal_stop.is_set() and not stopping and not recovering:
            stop()
            if child is None or child.poll() is not None: return
        if not stopping and not recovering and view.tick() == 'error':
            view_error()
        while True:
            try: kind, value = events.get_nowait()
            except queue.Empty: break
            if kind == 'url':
                url = value
                if not stopping: open_button.configure(state='normal')
                if not stopping:
                    status.set(tr('LibreGED est ouvert. Fermez cette fenêtre pour arrêter le moteur.', 'LibreGED is open. Close this window to stop the engine.'))
                    open_library()
                    if not tray_checked and not opts.no_tray:
                        tray_checked = True
                        tray = Tray(events, BASE/'web/assets/pwa-192.png', french)
                        tray.start()
            elif kind == 'setup' and not stopping:
                url = value
                open_button.configure(state='normal')
                status.set(tr('Terminez la configuration dans votre navigateur.', 'Complete setup in your browser.'))
                open_library()
            elif kind == 'error': last_error = value
            elif kind == 'desktop-activate':
                if value == 'show': force_visible = True
                if stopping or recovering or value == 'show' or not url or child is None or child.poll() is not None:
                    root.deiconify()
                    root.lift()
                if not stopping and not recovering and value == 'open':
                    if url: open_library()
            elif kind == 'tray-ready' and not stopping and not recovering and tray and not tray.cancelled.is_set():
                tray_active = True
                if value in ('native','xembed','win32'):
                    print('LibreGED NG: tray=' + value, flush=True)
                if not force_visible and not view.failed: root.withdraw()
            elif kind == 'tray-lost':
                if tray_active:
                    tray_active = False
                    root.deiconify()
            elif kind == 'tray-action' and tray_active and not stopping:
                if value == 'open': open_library()
                elif value == 'recovery': recover()
                elif value == 'quit': stop()
                elif value == 'controller':
                    root.deiconify()
                    root.lift()
            if finished: return
        if child is None or child.poll() is not None:
            if recovering:
                finish(); return
            if recover_requested:
                launch_recovery()
                root.after(100, tick)
                return
            if stopping:
                finish(); return
            if child is not None and child.returncode == 0:
                finish(); return
            if tray: tray.stop()
            tray_active = False
            root.deiconify()
            open_button.configure(state='disabled')
            if 'Profil déjà utilisé ou verrou inaccessible' in last_error:
                status.set(tr('Une autre instance utilise ce profil, ou le verrou est inaccessible. Quittez la version précédente avant de relancer. Ne supprimez pas le verrou.', 'Another instance uses this profile, or its lock is inaccessible. Quit the previous version before relaunching. Do not remove the lock.'))
            else:
                status.set(last_error or tr('Impossible de démarrer LibreGED. Vérifiez le profil et les journaux.', 'LibreGED could not start. Check the profile and logs.'))
            root.after(100, tick)
            return
        root.after(100, tick)
    try:
        child = subprocess.Popen(engine_command(args), stdin=subprocess.PIPE if use_pipe else subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, errors='replace',
                                 **({'encoding':'utf-8'} if use_pipe else {}),
                                 env=dict(os.environ, PYTHONUNBUFFERED='1'), **hidden_process_options())
        threading.Thread(target=read_output, args=(child,), daemon=True).start()
    except OSError as exc:
        last_error = str(exc)
    root.after(100, tick)
    handlers = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            handlers[sig] = signal.signal(sig, lambda *_: signal_stop.set())
    try: root.mainloop()
    finally:
        for sig, handler in handlers.items(): signal.signal(sig, handler)
        if tray:
            tray.stop()
            if use_pipe and tray.thread is not None:
                tray.thread.join(timeout=3)
        view.close(wait=True)
        if child is not None and child.poll() is None:
            if recovering:
                # Never force-close a recovery operation.
                child.wait()
            else:
                request_engine_stop(child, use_pipe)
                child.wait()
    return 0
