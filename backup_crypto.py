"""Versioned authenticated envelope for LibreGED backups.

AES-256-GCM per 1 MiB record, unique counter nonce per random archive key.
The fixed header and record position are authenticated; exact length is checked.
No external service, and no secret in the header or filenames.
"""
import hashlib
import hmac
import os
import struct
import tempfile
from contextlib import contextmanager
from pathlib import Path

MAGIC = b'LGBAK3\r\n'
HEADER = struct.Struct('>8s16s8sQ')
CHUNK = 1024 * 1024
ITERATIONS = 600_000
TAG = 16


def _aes():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.exceptions import InvalidTag
    except (ImportError, OSError) as exc:
        raise RuntimeError('Chiffrement indisponible : installez Python cryptography / Encryption unavailable: install Python cryptography') from exc
    return AESGCM, InvalidTag


def available():
    try:
        _aes()
        return True
    except RuntimeError:
        return False


def password_bytes(password, *, new=False):
    if not isinstance(password, str) or not password or (new and len(password) < 12):
        raise ValueError('Mot de passe requis (12 caractères minimum pour une nouvelle protection) / Password required (at least 12 characters for new protection)')
    raw = password.encode('utf-8')
    if len(raw) > 1024:
        raise ValueError('Mot de passe trop long / Password too long')
    return raw


def _derive(password, salt, purpose):
    return hashlib.pbkdf2_hmac('sha256', password_bytes(password), purpose + b'\0' + salt, ITERATIONS, dklen=32)


def make_verifier(password):
    password_bytes(password, new=True)
    salt = os.urandom(16)
    return {'version': 1, 'salt': salt.hex(), 'digest': _derive(password, salt, b'LibreGED password verifier v1').hex()}


def valid_verifier(value):
    try:
        return (isinstance(value, dict) and value.get('version') == 1 and
                len(bytes.fromhex(value['salt'])) == 16 and len(bytes.fromhex(value['digest'])) == 32)
    except (KeyError, TypeError, ValueError):
        return False


def check_password(password, verifier):
    if not valid_verifier(verifier):
        raise ValueError('Vérificateur de mot de passe invalide / Invalid password verifier')
    derived = _derive(password, bytes.fromhex(verifier['salt']), b'LibreGED password verifier v1')
    return hmac.compare_digest(derived, bytes.fromhex(verifier['digest']))


def is_encrypted(path):
    with open(path, 'rb') as f:
        encrypted=f.read(len(MAGIC)) == MAGIC
    if not encrypted and Path(path).suffix.lower()=='.lgbak':
        raise ValueError('En-tête de sauvegarde chiffrée invalide / Invalid encrypted backup header')
    return encrypted


def _records(size):
    n = max(1, (size + CHUNK - 1) // CHUNK)
    if n > 2**32:
        raise ValueError('Archive trop volumineuse / Archive too large')
    return n


def _record_parameters(header, prefix, index):
    counter = struct.pack('>I', index)
    return prefix + counter, header + counter


@contextmanager
def _new_file(path):
    # Never remove a pre-existing file, even when opening the destination fails.
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        Path(path).unlink(missing_ok=True)
        raise


def encrypt_file(source, destination, password):
    AESGCM, _ = _aes()
    password_bytes(password, new=True)
    with open(source, 'rb') as src:
        size = os.fstat(src.fileno()).st_size
        n = _records(size)
        salt, prefix = os.urandom(16), os.urandom(8)
        header = HEADER.pack(MAGIC, salt, prefix, size)
        aes = AESGCM(_derive(password, salt, b'LibreGED archive v1'))
        with _new_file(destination) as dst:
            dst.write(header)
            for i in range(n):
                length = min(CHUNK, size - i * CHUNK)
                plain = src.read(length)
                if len(plain) != length:
                    raise ValueError('Archive source modifiée / Source archive changed')
                nonce, aad = _record_parameters(header, prefix, i)
                dst.write(aes.encrypt(nonce, plain, aad))
            if src.read(1):
                raise ValueError('Archive source modifiée / Source archive changed')


def decrypt_file(source, destination, password):
    AESGCM, InvalidTag = _aes()
    password_bytes(password)
    failure = 'Mot de passe incorrect ou archive chiffrée altérée / Wrong password or damaged encrypted backup'
    with open(source, 'rb') as src:
        header = src.read(HEADER.size)
        if len(header) != HEADER.size:
            raise ValueError(failure)
        magic, salt, prefix, size = HEADER.unpack(header)
        n = _records(size)
        if magic != MAGIC or os.fstat(src.fileno()).st_size != HEADER.size + size + n * TAG:
            raise ValueError(failure)
        aes = AESGCM(_derive(password, salt, b'LibreGED archive v1'))
        try:
            with _new_file(destination) as dst:
                for i in range(n):
                    length = min(CHUNK, size - i * CHUNK) + TAG
                    record = src.read(length)
                    if len(record) != length:
                        raise ValueError(failure)
                    nonce, aad = _record_parameters(header, prefix, i)
                    dst.write(aes.decrypt(nonce, record, aad))
                if src.read(1):
                    raise ValueError(failure)
        except InvalidTag as exc:
            raise ValueError(failure) from exc


@contextmanager
def plain_archive(archive, password=None):
    """Authenticate the entire encrypted file before handing a ZIP to the restorer."""
    if not is_encrypted(archive):
        if password is not None:
            raise ValueError('Archive non chiffrée inattendue / Unexpected unencrypted archive')
        yield archive
        return
    if password is None:
        raise ValueError('Mot de passe de sauvegarde requis / Backup password required')
    with tempfile.TemporaryDirectory(prefix='libreged-decrypt-') as work:
        plain = Path(work) / 'archive.zip'
        decrypt_file(archive, plain, password)
        yield plain
