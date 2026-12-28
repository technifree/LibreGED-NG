"""Headless managed server provisioning; never creates a service implicitly."""
import argparse
import getpass
import os
import re
import sys
from pathlib import Path
from contextlib import ExitStack
from runtime_profile import ProfileLock, load_profile, save_profile
from setup_profile import prepare_setup, tls_context, validate_library, check_writable
from activation import active_data
from portable_mode import base_for_data


def require_network(data, web):
    if base_for_data(data) is not None:
        raise ValueError('Profil portable interdit pour le serveur / Portable profile is not a server')
    profile = load_profile(data)
    if not profile or profile.get('setup', {}).get('mode') != 'network':
        raise ValueError('Profil réseau HTTPS requis / Managed HTTPS network profile required')
    root = validate_library(profile['root'], data, web)
    settings = profile['setup']
    for key in ('https_cert', 'https_key'):
        if Path(settings[key]).resolve().is_relative_to(root):
            raise ValueError('Certificat ou clé dans les documents / TLS material inside library')
    tls_context(settings['https_cert'], settings['https_key'])
    return root, settings


def prepare(data, web, payload, port):
    data = Path(data).resolve()
    if base_for_data(data) is not None:
        raise ValueError('Profil portable interdit / Portable profile forbidden')
    with ProfileLock(data):
        if any(p.name != '.instance.lock' for p in data.iterdir()):
            raise ValueError('Utilisez un dossier de données vide / Choose an empty data directory')
        root, settings = prepare_setup(dict(payload, mode='network'), data, web, port)
        save_profile(data, root, settings)
    return root, settings


def check(data, web):
    anchor = Path(data).resolve()
    if not anchor.is_dir():
        raise ValueError('Profil introuvable / Profile not found')
    with ExitStack() as locks:
        locks.enter_context(ProfileLock(anchor))
        data = active_data(anchor)
        if data != anchor:
            locks.enter_context(ProfileLock(data))
        root, settings = require_network(data, web)
        check_writable(root)
    return root, settings


def systemd_quote(value):
    # Escape systemd specifiers and shell-style variable expansion; no shell is used.
    value = str(value)
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Caractère interdit dans le chemin / Invalid path character')
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'


def require_mount(root, mount):
    if sys.platform != 'linux':
        raise ValueError('Vérification de montage réservée à Linux / Mount guard requires Linux')
    point = Path(mount).expanduser().resolve()
    if not Path(root).resolve().is_relative_to(point) or not point.is_mount():
        raise ValueError('Montage documentaire indisponible / Document mount unavailable: ' + str(point))
    return point



class MountGuard:
    """Latch on a missing or replaced mount until an administrator restarts."""
    def __init__(self, root, mount):
        import threading
        self.root = Path(root).resolve()
        self.mount = require_mount(self.root, mount)
        self.identity = self._identity()
        self.failed = False
        self.lock = threading.Lock()

    def _identity(self):
        require_mount(self.root, self.mount)
        point = self.mount.stat()
        root = self.root.stat()
        if not self.root.is_dir():
            raise ValueError('Document root unavailable')
        return (point.st_dev, point.st_ino, root.st_dev, root.st_ino)

    def __call__(self):
        from storage import StorageUnavailable
        with self.lock:
            if not self.failed:
                try:
                    self.failed = self._identity() != self.identity
                except (OSError, ValueError):
                    self.failed = True
            if self.failed:
                raise StorageUnavailable('Stockage NAS indisponible ou remplacé : vérifier le montage puis redémarrer le service / NAS unavailable or replaced: check mount and restart service')

def linux_unit(data, user, executable, source=None, mount=None):
    if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_-]*', user) or user == 'root':
        raise ValueError('Compte de service non root requis / Non-root service account required')
    args = [str(Path(executable).resolve())]
    if source: args.append(str(Path(source).resolve()))
    args += ['--server-service', '--data', str(Path(data).resolve())]
    if mount is not None:
        args += ['--server-mount', str(Path(mount).resolve())]
    return ('[Unit]\nDescription=LibreGED NG Server\nWants=network-online.target\nAfter=network-online.target remote-fs.target\n\n'
            '[Service]\nType=simple\nUser='+user+'\nExecStart='+ ' '.join(map(systemd_quote,args))+'\n'
            'Restart=on-failure\nRestartSec=5\nTimeoutStopSec=180\nUMask=0077\nNoNewPrivileges=true\n'
            'PrivateTmp=true\n\n[Install]\nWantedBy=multi-user.target\n')


def cli(args, web):
    parser = argparse.ArgumentParser(description='LibreGED NG Server / Configuration hors interface graphique')
    parser.add_argument('action', choices=['prepare','check','systemd','interactive','gui','launchd'])
    parser.add_argument('--data')
    parser.add_argument('--lang', choices=['fr','en'], default='fr')
    parser.add_argument('--password-stdin', action='store_true', help='Read one password line from stdin for automation')
    parser.add_argument('--root'); parser.add_argument('--hostname'); parser.add_argument('--cert'); parser.add_argument('--key')
    parser.add_argument('--port', type=int, default=8765); parser.add_argument('--user'); parser.add_argument('--mount-point')
    opts = parser.parse_args(args)
    try:
        if opts.action in ('interactive','gui'):
            from server_setup_cli import interactive, graphical
            return (interactive if opts.action == 'interactive' else graphical)(web, opts.lang)
        if not opts.data:
            raise ValueError('--data required')
        if opts.action == 'prepare':
            if not all((opts.root,opts.hostname,opts.cert,opts.key)) or not 1 <= opts.port <= 65535:
                raise ValueError('Paramètres réseau incomplets / Missing network settings')
            if opts.password_stdin:
                password = sys.stdin.readline(1024).rstrip('\r\n')
                confirmation = password
            else:
                if not sys.stdin.isatty():
                    raise ValueError('Terminal interactif requis / Use --password-stdin for automation')
                password = getpass.getpass('Mot de passe administrateur / Administrator password: ')
                confirmation = getpass.getpass('Confirmation: ')
            from server_setup_cli import provision
            root, settings = provision(opts.data, web, dict(root=opts.root, hostname=opts.hostname, cert=opts.cert,key=opts.key,password=password,confirmation=confirmation),opts.port)
        elif opts.action == 'launchd':
            if sys.platform != 'darwin' or not opts.user:
                raise ValueError('macOS and --user required')
            import pwd
            if pwd.getpwnam(opts.user).pw_uid == 0:
                raise ValueError('Root forbidden')
            from distribution_runtime import frozen
            print(launchd_unit(opts.data, opts.user, sys.executable, None if frozen() else Path(__file__).with_name('libreged_launcher.py')), end='')
            return 0
        elif opts.action == 'check':
            root, settings = check(opts.data, web)
        else:
            if sys.platform != 'linux' or not opts.user:
                raise ValueError('Linux et --user requis / Linux and --user required')
            import pwd
            if pwd.getpwnam(opts.user).pw_uid == 0:
                raise ValueError('Compte root interdit / Root account forbidden')
            from distribution_runtime import frozen
            print(linux_unit(opts.data,opts.user,sys.executable,None if frozen() else Path(__file__).with_name('libreged_launcher.py'),opts.mount_point),end='')
            return 0
        print(f"Profil HTTPS prêt / HTTPS profile ready: https://{settings['hostname']}:{settings['port']}/")
        print(f'Documents: {root}')
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,EOFError) as exc:
        parser.exit(1,f'LibreGED Server: {exc}\n')


def launchd_unit(data, user, executable, source=None):
    import plistlib
    if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_-]*', user) or user == 'root':
        raise ValueError('Non-root service account required')
    args = [str(Path(executable).resolve())]
    if source: args.append(str(Path(source).resolve()))
    args += ['--server-service', '--data', str(Path(data).resolve())]
    return plistlib.dumps(dict(Label='org.technifree.libreged-ng.server', UserName=user,
        ProgramArguments=args, RunAtLoad=True, KeepAlive={'SuccessfulExit':False},
        ThrottleInterval=10, ExitTimeOut=180, Umask=0o077)).decode('utf-8')
