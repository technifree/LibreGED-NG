"""Installed profile and OS-managed process lock."""
import json
import os
import sys
import tempfile
from pathlib import Path


def installed_data():
    home = Path.home()
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA') or home / 'AppData' / 'Local') / 'LibreGED-NG'
    if sys.platform == 'darwin':
        return home / 'Library' / 'Application Support' / 'LibreGED-NG'
    return Path(os.environ.get('XDG_DATA_HOME') or home / '.local' / 'share') / 'LibreGED-NG'


class ProfileLock:
    def __init__(self, data):
        self.data = Path(data)

    def __enter__(self):
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.file = (self.data / '.instance.lock').open('a+b')
        try:
            if os.name == 'nt':
                import msvcrt
                self.file.seek(0, 2)
                if not self.file.tell():
                    self.file.write(b'0'); self.file.flush()
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            raise RuntimeError('Profil déjà utilisé ou verrou inaccessible : ' + str(self.data)) from exc
        return self

    def __exit__(self, *exc):
        self.file.close()  # Never unlink the lock file.


def load_profile(data):
    config = Path(data) / 'profile.json'
    if config.exists():
        value = json.loads(config.read_text(encoding='utf-8'))
        if not isinstance(value, dict) or value.get('schema') != 1 or not isinstance(value.get('root'), str) or not value['root']:
            raise ValueError('Configuration du profil invalide')
        if 'setup' in value:
            from setup_profile import validate_settings
            validate_settings(value['setup'])
        from portable_mode import decode
        value['root'] = decode(data, value['root'])
        return value
    return None


def installed_root(data, requested=None):
    value = load_profile(data)
    if value is not None:
        root = Path(value['root']).resolve()
        if requested is not None and Path(requested).expanduser().resolve() != root:
            raise ValueError('Bibliothèque différente du profil existant : utiliser un autre --data')
        if not root.is_dir():
            raise ValueError('Bibliothèque du profil indisponible : ' + str(root))
        return root
    from portable_mode import default_root
    return Path(requested or default_root(data)).expanduser().resolve()


def save_profile(data, root, settings=None):
    config = Path(data) / 'profile.json'
    if config.exists():
        return
    value = {'schema': 1, 'root': str(root)}
    if settings is not None:
        value['setup'] = settings
    write_profile(data, value)

def write_profile(data, value):
    config = Path(data) / 'profile.json'
    if 'setup' in value:
        from setup_profile import validate_settings
        validate_settings(value['setup'])
    from portable_mode import encode
    value = dict(value, root=encode(data, value['root']))
    fd, name = tempfile.mkstemp(prefix='.profile-', dir=data)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, config)
    finally:
        Path(name).unlink(missing_ok=True)
