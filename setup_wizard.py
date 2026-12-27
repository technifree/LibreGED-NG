"""Assistant de premier lancement : serveur éphémère, boucle locale et capacité aléatoire."""
import itertools
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from browser_launch import open_browser
from setup_profile import absolute_path, dependencies, prepare_setup, validate_library


class SetupServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, data, web, port):
        super().__init__(('127.0.0.1', 0), SetupHandler)
        self.data, self.web, self.target_port = Path(data), Path(web), port
        self.token = secrets.token_urlsafe(32)
        self.origin = 'http://127.0.0.1:' + str(self.server_address[1])
        self.result = None
        self.done = threading.Event()
        self.commit_lock = threading.Lock()
        self.last_activity = time.monotonic()
        self.startup = {'state': 'starting'}

    def touch(self):
        self.last_activity = time.monotonic()

    def idle_expired(self, timeout=1800):
        return time.monotonic() - self.last_activity >= timeout

    def report_startup(self, state, url=None):
        self.startup = {'state': state}
        if url:
            self.startup['url'] = url
        timer = threading.Timer(120, self.close_setup)
        timer.daemon = True
        timer.start()

    def close_setup(self):
        self.shutdown()
        self.server_close()

    def info(self):
        drives = []
        if os.name == 'nt':
            drives = [str(Path(letter + ':\\')) for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
                      if Path(letter + ':\\').is_dir()]
        else:
            drives = ['/']
        from portable_mode import default_root, base_for_data
        base = base_for_data(self.data)
        return {'home': str(base or Path.home()), 'default_root': str(default_root(self.data)),
                'portable': base is not None, 'drives': drives, 'dependencies': dependencies(), 'port': self.target_port or 8765}


class SetupHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, *args):
        pass  # Jamais de journal du ticket, des chemins ou du mot de passe.

    def send_content(self, code, body, content_type):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json(self, code, payload):
        self.send_content(code, json.dumps(payload, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def host_ok(self):
        return self.headers.get('Host') == self.server.origin.removeprefix('http://')

    def authenticated(self):
        token = self.headers.get('X-LibreGED-Setup', '')
        return len(token) < 128 and secrets.compare_digest(token.encode('utf-8'), self.server.token.encode('ascii'))

    def do_GET(self):
        if not self.host_ok():
            return self.json(403, {'error': 'Hôte non autorisé / Host not allowed'})
        # Seules ces ressources statiques sont exposées, jamais le répertoire web entier.
        files = {'/': ('setup.html', 'text/html; charset=utf-8'),
                 '/setup.css': ('setup.css', 'text/css; charset=utf-8'),
                 '/setup.js': ('setup.js', 'text/javascript; charset=utf-8'),
                 '/logo.png': ('assets/logo.png', 'image/png')}
        if self.path in files:
            filename, content_type = files[self.path]
            return self.send_content(200, (self.server.web / filename).read_bytes(), content_type)
        if self.authenticated() and self.path == '/api/status' and self.server.result is not None:
            return self.json(200, self.server.startup)
        if not self.authenticated() or self.server.done.is_set():
            return self.json(403, {'error': 'Session de configuration invalide / Invalid setup session'})
        self.server.touch()
        if self.path == '/api/heartbeat':
            return self.json(200, {'ok': True})
        if self.path == '/api/info':
            return self.json(200, self.server.info())
        return self.json(404, {'error': 'Ressource introuvable / Not found'})

    def do_POST(self):
        if not self.host_ok() or self.headers.get('Origin') != self.server.origin or not self.authenticated():
            return self.json(403, {'error': 'Requête non autorisée / Request not allowed'})
        if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
            return self.json(415, {'error': 'JSON requis / JSON required'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16384:
                return self.json(413, {'error': 'Requête trop volumineuse / Request too large'})
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError('Requête invalide / Invalid request')
            with self.server.commit_lock:
                if self.server.done.is_set():
                    return self.json(409, {'error': 'Configuration terminée / Setup completed'})
                self.server.touch()
                if self.path == '/api/browse':
                    path = absolute_path(payload.get('path'))
                    with os.scandir(path) as entries:
                        dirs = [entry.name for entry in itertools.islice(
                            (e for e in entries if e.is_dir()), 501)]
                    return self.json(200, {'path': str(path), 'parent': str(path.parent),
                                           'dirs': sorted(dirs[:500], key=str.casefold), 'truncated': len(dirs) > 500})
                if self.path == '/api/check-library':
                    root = validate_library(payload.get('root'), self.server.data, self.server.web, payload.get('create') is True)
                    return self.json(200, {'root': str(root), 'exists': root.exists()})
                if self.path == '/api/finish':
                    result = prepare_setup(payload, self.server.data, self.server.web, self.server.target_port)
                    self.server.result = result
                    try:
                        self.json(200, {'ok': True})
                    finally:
                        self.server.done.set()
                    return
                if self.path == '/api/cancel':
                    try:
                        self.json(200, {'ok': True})
                    finally:
                        self.server.done.set()
                    return
                return self.json(404, {'error': 'Opération inconnue / Unknown operation'})
        except (BrokenPipeError, ConnectionResetError):
            return
        except PermissionError:
            return self.json(400, {'error': 'Droits insuffisants sur ce dossier / Insufficient folder permissions'})
        except OSError:
            return self.json(400, {'error': 'Dossier ou fichier inaccessible / Folder or file unavailable'})
        except (ValueError, TypeError) as exc:
            return self.json(400, {'error': str(exc)})


def run_setup(data, web, port, *, open_ui=True, stop_event=None):
    server = SetupServer(data, web, port)
    url = server.origin + '/#' + server.token
    print('Première configuration / First-time setup : ' + url, flush=True)
    print('Ctrl+C pour annuler / to cancel', flush=True)
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True)
    thread.start()
    handoff = False
    try:
        if open_ui:
            open_browser(url)
        while not server.done.wait(1):
            if stop_event is not None and stop_event.is_set():
                # Do not interrupt a validation that is committing.
                with server.commit_lock:
                    if not server.done.is_set():
                        server.done.set()
                        return None
            # Ne jamais expirer pendant une validation en cours.
            if server.commit_lock.acquire(blocking=False):
                try:
                    if not server.done.is_set() and server.idle_expired():
                        server.done.set()
                        print('Configuration inactive expirée / Inactive setup expired.', flush=True)
                        return None
                finally:
                    server.commit_lock.release()
        if server.result is None:
            return None
        handoff = True
        return server.result, server
    except KeyboardInterrupt:
        return None
    finally:
        if not handoff:
            server.close_setup()
            thread.join()
