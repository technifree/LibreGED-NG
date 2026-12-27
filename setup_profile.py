"""Configuration initiale locale et identifiant administrateur persistant.

Aucune clé privée ni aucun mot de passe en clair n'est copié dans le profil.
"""
import hashlib
import ipaddress
import os
import re
import secrets
import shutil
import ssl
import tempfile
from pathlib import Path
from access_control import ITERATIONS
from distribution_runtime import office_executable


class AdminCredential:
    def __init__(self, value):
        if not isinstance(value, dict) or set(value) != {'salt', 'digest', 'iterations'}:
            raise ValueError('Identifiant administrateur invalide')
        if value['iterations'] != ITERATIONS:
            raise ValueError('Paramètres de hachage invalides')
        if not isinstance(value['salt'], str) or not re.fullmatch(r'[0-9a-f]{48}', value['salt']):
            raise ValueError('Identifiant administrateur invalide')
        if not isinstance(value['digest'], str) or not re.fullmatch(r'[0-9a-f]{64}', value['digest']):
            raise ValueError('Identifiant administrateur invalide')
        self.salt = bytes.fromhex(value['salt'])
        self.digest = bytes.fromhex(value['digest'])

    @classmethod
    def create(cls, password):
        if not isinstance(password, str) or not 12 <= len(password) <= 256:
            raise ValueError('Le mot de passe doit comporter entre 12 et 256 caractères.')
        salt = secrets.token_bytes(24)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, ITERATIONS)
        return {'salt': salt.hex(), 'digest': digest.hex(), 'iterations': ITERATIONS}

    def verify(self, password):
        if not isinstance(password, str) or not 12 <= len(password) <= 256:
            return False
        digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), self.salt, ITERATIONS)
        return secrets.compare_digest(self.digest, digest)


def valid_hostname(value):
    if not isinstance(value, str):
        raise ValueError('Nom réseau invalide')
    value = value.strip().lower()
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        if (len(value) > 253 or not value or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
                for label in value.split('.')) or value == 'localhost' or value.endswith('.localhost')
                or not any(c.isalpha() for c in value)):
            raise ValueError('Nom réseau invalide (ex. ged.maison.example)')
        return value
    if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_multicast or ip.is_link_local:
        raise ValueError('Utilisez une adresse IPv4 privée du réseau local')
    return value


def absolute_path(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4096 or '\x00' in value:
        raise ValueError('Chemin invalide')
    path = Path(value.strip()).expanduser()
    if not path.is_absolute():
        raise ValueError('Indiquez un chemin absolu')
    return path.resolve()


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError('Configuration du mode invalide')
    if settings == {'mode': 'local'}:
        return settings
    if set(settings) != {'mode', 'hostname', 'https_cert', 'https_key', 'port', 'admin'} or settings['mode'] != 'network':
        raise ValueError('Configuration du mode réseau invalide')
    if valid_hostname(settings['hostname']) != settings['hostname']:
        raise ValueError('Nom réseau invalide')
    for key in ('https_cert', 'https_key'):
        if not isinstance(settings[key], str) or not Path(settings[key]).is_absolute():
            raise ValueError('Chemin de certificat invalide')
    if type(settings['port']) is not int or not 1 <= settings['port'] <= 65535:
        raise ValueError('Port réseau invalide')
    AdminCredential(settings['admin'])
    return settings


def tls_context(cert, key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # Un mot de passe de clé privée ne doit pas provoquer une saisie interactive.
    context.load_cert_chain(cert, key, password=lambda: '')
    return context


def validate_library(value, data, web, create=False):
    root = absolute_path(value)
    data, web = Path(data).resolve(), Path(web).resolve()
    if (data.is_relative_to(root) or root.is_relative_to(data)
            or web.is_relative_to(root) or root.is_relative_to(web)):
        raise ValueError('La bibliothèque doit être indépendante des données internes et du programme.')
    from portable_mode import base_for_data
    portable = base_for_data(data)
    if portable is not None and root.is_relative_to(portable) and not root.is_relative_to(portable/'Documents'):
        raise ValueError('Choisissez Documents ou un dossier externe au programme / Choose Documents or a folder outside the portable program')
    if root.exists() and not root.is_dir():
        raise ValueError('Le chemin ne désigne pas un dossier.')
    if not root.exists() and not create:
        raise ValueError('Ce dossier n’existe pas. Autorisez sa création.')
    if root.exists():
        # Vérifier le droit d'énumération sans modifier de document.
        with os.scandir(root) as entries:
            next(entries, None)
    return root


def check_writable(root):
    root.mkdir(parents=True, exist_ok=True)
    # Aucun fichier existant n'est écrasé ; suppression même en cas d'erreur.
    with tempfile.NamedTemporaryFile(prefix='.libreged-setup-', dir=root):
        pass


def dependencies():
    return {
        'office': bool(office_executable()),
        'pdf': bool(shutil.which('pdftotext')),
        'scan': bool(shutil.which('scanimage')),
        'scan_pdf': bool(shutil.which('img2pdf')),
    }


def prepare_setup(payload, data, web, port):
    if not isinstance(payload, dict) or payload.get('mode') not in ('local', 'network'):
        raise ValueError('Mode de fonctionnement invalide')
    root = validate_library(payload.get('root'), data, web, payload.get('create') is True)
    mode = payload['mode']
    from portable_mode import base_for_data
    if base_for_data(data) is not None and mode != 'local':
        raise ValueError('Mode portable réservé à un usage local / Portable edition is local only')
    settings = {'mode': mode}
    if mode == 'network':
        hostname = valid_hostname(payload.get('hostname'))
        cert = absolute_path(payload.get('cert'))
        key = absolute_path(payload.get('key'))
        # Ne jamais indexer une clé privée ni la rendre accessible dans la GED.
        if cert.is_relative_to(root) or key.is_relative_to(root):
            raise ValueError('Placez le certificat et la clé privée hors de la bibliothèque.')
        if not cert.is_file() or not key.is_file():
            raise ValueError('Certificat ou clé privée introuvable.')
        password = payload.get('password')
        if password != payload.get('confirmation'):
            raise ValueError('Les deux mots de passe sont différents.')
        admin = AdminCredential.create(password)
        try:
            tls_context(str(cert), str(key))
        except (OSError, ssl.SSLError, ValueError) as exc:
            raise ValueError('Le certificat ou la clé privée PEM ne peut pas être chargé. Vérifiez la paire et le format.') from exc
        settings.update(hostname=hostname, https_cert=str(cert), https_key=str(key), port=port or 8765, admin=admin)
    validate_settings(settings)
    check_writable(root)
    return root, settings
