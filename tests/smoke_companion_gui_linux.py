"""Recette Tk réelle (Xvfb possible), application associée simulée, serveur HTTP local réel."""
import http.cookiejar
import json
import os
from pathlib import Path
import sys
import subprocess
import time
import tempfile
import threading
import urllib.request
from unittest.mock import patch
import tkinter as tk

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from server import Application, Server
from companion import companion


def main():
    import gc
    gc.disable()  # Tcl interpreter finalizers must run on the GUI thread.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        docs = base / 'documents'; docs.mkdir()
        original = docs / 'rapport.txt'; original.write_text('Original', encoding='utf-8')
        app = Application(docs, base / 'data')
        server = Server(('127.0.0.1', 0), app)
        origin = f'http://127.0.0.1:{server.server_address[1]}'
        threading.Thread(target=server.serve_forever, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def api(path, payload=None):
            headers = {'Content-Type': 'application/json', 'Origin': origin}
            if payload is not None: headers['X-LibreGED-CSRF'] = csrf
            req = urllib.request.Request(origin + '/api/' + path, data=json.dumps(payload).encode() if payload is not None else None, headers=headers)
            with opener.open(req, timeout=5) as response: return json.load(response)
        csrf = api('bootstrap')['csrf']
        def children(widget):
            for child in widget.winfo_children():
                yield child
                yield from children(child)
        real_tk = tk.Tk
        def open_and_act(mode, text, commit=False):
            uri = api('native/ticket', {'path': 'rapport.txt', 'mode': mode})['uri']
            opened = []; errors = []; rootbox = []
            def root_factory():
                root = real_tk(); rootbox.append(root)
                root.report_callback_exception = lambda *exc: (errors.append(exc[1]), root.destroy())
                def act():
                    buttons = {w.cget('text'): w for w in children(root) if getattr(w,"is_libreged_button",False)}
                    if not buttons:
                        root.after(100, act); return
                    if commit: buttons['Enregistrer les modifications dans la GED'].invoke()
                    buttons['Terminer'].invoke()
                root.after(100, act)
                def timeout(): errors.append(RuntimeError('Délai GUI dépassé')); root.destroy()
                root.after(5000, timeout)
                return root
            def simulated_application(path):
                opened.append(path)
                path.write_text(text, encoding='utf-8')
            with patch.dict(os.environ, {'XDG_CACHE_HOME': str(base / 'cache'), 'XDG_CONFIG_HOME': str(base / 'config')}), \
                 patch.object(tk, 'Tk', side_effect=root_factory), \
                 patch.object(companion, '_open_with_default', side_effect=simulated_application), \
                 patch.object(companion, '_trust_dialog', return_value='always'), \
                 patch.object(companion.Dialogs, 'askyesno', return_value=True), \
                 patch.object(companion.Dialogs, 'askyesnocancel', return_value=False), \
                 patch.object(companion.Dialogs, 'showinfo'), \
                 patch.object(companion.Dialogs, 'showerror', side_effect=lambda *a, **k: errors.append(RuntimeError(str(a)))):
                # isinstance(..., tk.Button) remains a real Tk check.
                assert companion.run_gui(uri) == 0
            assert not errors, errors
            assert len(opened) == 1 and opened[0].read_text() == text
            return opened[0]
        try:
            copy = open_and_act('copy', 'Copie modifiée'); gc.collect()
            assert original.read_text() == 'Original'
            assert (copy.parent / '.disposable').exists()
            print('PASS: fenêtre Tk et copie modifiée sans effet sur la GED')
            edited = open_and_act('edit', 'Version suivante', commit=True); gc.collect()
            assert original.read_text() == 'Version suivante'
            versions = api('native/versions?path=rapport.txt')['items']
            assert len(versions) == 1
            print('PASS: fenêtre Tk, réintégration réelle et historique')
            unsent = open_and_act('edit', 'Modifications non envoyées'); gc.collect()
            assert original.read_text() == 'Version suivante'
            assert not (unsent.parent / '.disposable').exists()
            # Simuler un nettoyage à J+8 : seules les copies de lecture expirent.
            old = __import__('time').time() - 8 * 86400
            for path in (copy.parent, edited.parent, unsent.parent): os.utime(path, (old, old))
            with patch.dict(os.environ, {'XDG_CACHE_HOME': str(base / 'cache')}): companion._new_workdir('copy')
            assert not copy.exists() and edited.exists() and unsent.exists()
            print('PASS: conservation des modifications non envoyées, nettoyage des copies de lecture')
            # Le chemin installé doit effectivement transmettre le ticket au processus enfant.
            launcher = base / 'bin'; launcher.mkdir()
            marker = base / 'opened.txt'
            xdg_open = launcher / 'xdg-open'
            xdg_open.write_text('#!/bin/sh\nprintf "%s" "$1" > "$GED_OPEN_MARKER"\n', encoding='utf-8')
            xdg_open.chmod(0o700)
            env = {'XDG_CACHE_HOME': str(base / 'cache'), 'XDG_CONFIG_HOME': str(base / 'integrated-config'),
                   'PATH': str(launcher) + os.pathsep + os.environ['PATH'], 'GED_OPEN_MARKER': str(marker)}
            children_started = []
            real_popen = subprocess.Popen
            def track_process(*args, **kwargs):
                process = real_popen(*args, **kwargs); children_started.append(process); return process
            app.native_local_launch = True
            try:
                with patch.dict(os.environ, env), patch('server.subprocess.Popen', side_effect=track_process):
                    result = api('native/ticket', {'path': 'rapport.txt', 'mode': 'copy', 'launch_local': True})
                    assert result['launched'] and 'uri' not in result
                    deadline = time.monotonic() + 10
                    while (not marker.exists() or not marker.stat().st_size) and time.monotonic() < deadline:
                        if children_started and children_started[0].poll() is not None:
                            raise AssertionError('Le compagnon intégré a quitté prématurément')
                        time.sleep(.05)
                    assert marker.exists() and marker.stat().st_size, 'Le compagnon intégré n’a pas lancé l’ouverture'
                    assert Path(marker.read_text()).read_text() == 'Version suivante'
                    assert original.read_text() == 'Version suivante'
                    print('PASS: lancement du vrai processus intégré, ticket via stdin et ouverture locale')
            finally:
                app.native_local_launch = False
                for process in children_started:
                    if process.poll() is None: process.terminate()
                    process.wait(timeout=5)
        finally:
            server.shutdown(); server.server_close()

if __name__ == '__main__': main()
