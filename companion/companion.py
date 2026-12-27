#!/usr/bin/env python3
"""Compagnon facultatif LibreGED NG : ouverture native à la demande.

Aucun service réseau local n'est créé. Le programme est lancé uniquement par
le gestionnaire d'URL libreged:// ou le lanceur local intégré.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import locale
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import (
    HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener
)

APP_NAME = "LibreGED Companion"
VERSION = "0.5.3"
LOGO_PNG = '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'
LANG = "fr"

def tr(fr, en):
    return en if LANG == "en" else fr

MAX_SIZE = 250 * 1024 * 1024
ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx",
    ".odt", ".ods", ".odp", ".rtf", ".txt", ".csv", ".md", ".eml",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp",
}
TICKET_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")


class CompanionError(Exception):
    def __init__(self,message,status=None):
        super().__init__(message)
        self.status=status


class CertificateTrustError(CompanionError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Un jeton ne doit jamais être transféré vers une autre origine.
        return None


def parse_protocol_uri(value: str) -> tuple[str, str]:
    if not isinstance(value, str) or len(value) > 4096:
        raise CompanionError(tr("Lien LibreGED trop long ou invalide.", "LibreGED link is too long or invalid."))
    try:
        parsed = urlsplit(value)
    except ValueError:
        raise CompanionError(tr("Lien LibreGED mal formé.", "Malformed LibreGED link.")) from None
    if parsed.scheme.lower() != "libreged" or parsed.netloc.lower() != "open" or parsed.path not in ("", "/"):
        raise CompanionError(tr("Cette commande LibreGED n'est pas reconnue.", "This LibreGED command is not recognised."))
    try:
        query = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise CompanionError(tr("Paramètres du lien LibreGED invalides.", "Invalid LibreGED link parameters.")) from None
    if set(query) != {"server", "ticket"} or any(len(v) != 1 for v in query.values()):
        raise CompanionError(tr("Le lien LibreGED est incomplet.", "The LibreGED link is incomplete."))
    server = validate_server_origin(query["server"][0])
    ticket = query["ticket"][0]
    if not TICKET_RE.fullmatch(ticket):
        raise CompanionError(tr("L'autorisation temporaire est invalide.", "The temporary authorisation is invalid."))
    return server, ticket


def validate_server_origin(value: str) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        raise CompanionError(tr("Adresse du serveur invalide.", "Invalid server address."))
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
    except ValueError:
        raise CompanionError(tr("Adresse du serveur mal formée.", "Malformed server address.")) from None
    if parsed.scheme not in ("https", "http") or not hostname:
        raise CompanionError(tr("Le serveur LibreGED doit utiliser HTTPS.", "The LibreGED server must use HTTPS."))
    if parsed.username is not None or parsed.password is not None:
        raise CompanionError(tr("Les identifiants intégrés dans l'adresse sont interdits.", "Credentials embedded in the address are not allowed."))
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise CompanionError(tr("L'adresse du serveur doit désigner la racine de LibreGED.", "The server address must point to the LibreGED root."))
    try:
        port = parsed.port
    except ValueError:
        raise CompanionError(tr("Port du serveur invalide.", "Invalid server port.")) from None
    host = hostname
    if parsed.scheme == "http":
        # HTTP n'est accepté que pour une édition autonome sur la machine locale.
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.lower() == "localhost"
        if not loopback:
            raise CompanionError(tr("HTTP est refusé pour un serveur distant. Une connexion HTTPS valide est obligatoire.", "HTTP is not allowed for a remote server. A valid HTTPS connection is required."))
    netloc = parsed.netloc
    if not netloc or any(c in netloc for c in ("\r", "\n", "\\", "@")):
        raise CompanionError(tr("Adresse du serveur invalide.", "Invalid server address."))
    return f"{parsed.scheme}://{netloc}"


def _config_root() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData/Roaming")
        return Path(base) / "LibreGED" / "Companion"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LibreGED" / "Companion"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "libreged-companion"


def _cache_root() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        return Path(base) / "LibreGED" / "Companion"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "LibreGED" / "Companion"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "libreged-companion"


def _private_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass


def _trusted_servers_file() -> Path:
    root = _config_root()
    _private_mkdir(root)
    return root / "trusted-servers.json"


def trusted_origins() -> set[str]:
    path = _trusted_servers_file()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, list):
            return {validate_server_origin(item) for item in value if isinstance(item, str)}
    except (OSError, ValueError, CompanionError):
        pass
    return set()


def _atomic_private_json(path: Path, value) -> None:
    _private_mkdir(path.parent)
    fd, temporary = tempfile.mkstemp(prefix=".new-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def trust_origin(origin: str) -> None:
    values = trusted_origins()
    values.add(validate_server_origin(origin))
    _atomic_private_json(_trusted_servers_file(), sorted(values))


def _ca_record(origin: str) -> Path:
    origin = validate_server_origin(origin)
    return _config_root() / "certificates" / (hashlib.sha256(origin.encode()).hexdigest() + ".json")


def _tls_context(origin: str):
    record = _ca_record(origin)
    if not record.exists():
        return ssl.create_default_context()
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
        if data["origin"] != origin:
            raise ValueError("origin")
        # Un certificat personnalisé ne s'applique qu'à cette origine exacte.
        # La vérification de la chaîne et du nom reste obligatoire.
        return ssl.create_default_context(cadata=data["pem"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CertificateTrustError(tr("Certificat privé illisible. Retirez-le dans les paramètres puis réessayez.", "Private certificate cannot be read. Remove it in settings and try again.")) from None


def configure_ca(origin: str, certificate: Path, expected_sha256: str) -> None:
    origin = validate_server_origin(origin)
    if urlsplit(origin).scheme != "https":
        raise CompanionError(tr("Un certificat nécessite une adresse HTTPS.", "A certificate requires an HTTPS address."))
    try:
        with certificate.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("size")
        pem = raw.decode("ascii").strip()
        if not re.fullmatch(r"-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----", pem):
            raise ValueError("pem")
        der = ssl.PEM_cert_to_DER_cert(pem)
        fingerprint = hashlib.sha256(der).hexdigest()
    except (OSError, ValueError, UnicodeError) as exc:
        raise CompanionError(tr("Sélectionnez un seul certificat public au format PEM (jamais une clé privée).", "Select a single public PEM certificate (never a private key).")) from None
    expected = re.sub(r"[:\s]", "", expected_sha256).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or fingerprint != expected:
        raise CompanionError(tr("L’empreinte SHA-256 ne correspond pas au certificat fourni par votre administrateur.", "The SHA-256 fingerprint does not match the certificate supplied by your administrator."))
    try:
        context = ssl.create_default_context(cadata=pem)
    except (OSError, ValueError):
        raise CompanionError(tr("Ce certificat n’est pas utilisable comme certificat de confiance.", "This certificate cannot be used as a trust certificate.")) from None
    check_server(origin, context=context)
    _atomic_private_json(_ca_record(origin), {"origin": origin, "pem": pem})


def configured_origins() -> set[str]:
    values = trusted_origins()
    for path in (_config_root() / "certificates").glob("*.json"):
        try:
            origin = validate_server_origin(json.loads(path.read_text(encoding="utf-8"))["origin"])
            if _ca_record(origin) == path:
                values.add(origin)
        except (OSError, ValueError, KeyError, TypeError, CompanionError):
            pass
    return values


def forget_origin(origin: str) -> None:
    origin = validate_server_origin(origin)
    values = trusted_origins()
    values.discard(origin)
    _atomic_private_json(_trusted_servers_file(), sorted(values))
    _ca_record(origin).unlink(missing_ok=True)


def _connection_error(exc):
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(reason, ssl.SSLCertVerificationError):
        return CertificateTrustError(tr(
            "Le certificat HTTPS n’est pas reconnu ou ne correspond pas à l’adresse de la bibliothèque. Vérifiez le certificat avec votre administrateur.",
            "The HTTPS certificate is not trusted or does not match the library address. Check the certificate with your administrator."))
    if isinstance(reason, ssl.SSLError):
        return CompanionError(tr("La connexion TLS a échoué. Vérifiez la configuration HTTPS du serveur.", "The TLS connection failed. Check the server HTTPS configuration."))
    return CompanionError(tr("Le serveur est inaccessible. Vérifiez son adresse, votre réseau et son démarrage.", "The server is unreachable. Check its address, your network and whether it is running."))


def _opener(origin=None, context=None):
    # Aucun proxy système, aucune redirection, aucune désactivation TLS.
    return build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler(context=context or (_tls_context(origin) if origin and urlsplit(origin).scheme == "https" else ssl.create_default_context())))


def _server_error(status: int, detail: str = "") -> str:
    if LANG == "fr" and detail:
        return str(detail)
    labels = {
        401: tr("Votre autorisation a expiré. Demandez une nouvelle ouverture dans LibreGED.", "Your authorisation has expired. Request a new opening in LibreGED."),
        403: tr("Vous n’avez pas les droits nécessaires pour cette opération.", "You do not have permission for this operation."),
        409: tr("Le document a changé sur le serveur. Conservez votre copie locale.", "The document has changed on the server. Keep your local copy."),
        410: tr("Le lien a expiré ou a déjà été utilisé. Demandez une nouvelle ouverture.", "The link has expired or has already been used. Request a new opening."),
    }
    label = labels.get(status, tr(f"Demande refusée (HTTP {status}).", f"Request refused (HTTP {status})."))
    return label + ("\n\n" + tr("Détail du serveur : ", "Server details: ") + str(detail) if detail else "")


def _json_request(origin: str, endpoint: str, payload: dict) -> dict:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = Request(
        origin + endpoint,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with _opener(origin).open(request, timeout=25) as response:
            data = json.loads(response.read(64 * 1024).decode("utf-8"))
    except HTTPError as exc:
        try:
            data = json.loads(exc.read(16 * 1024).decode("utf-8"))
            message = data.get("error", "")
        except Exception:
            message = ""
        raise CompanionError(_server_error(exc.code, message),status=exc.code) from None
    except (URLError, TimeoutError, ssl.SSLError, OSError) as exc:
        raise _connection_error(exc) from None
    except (ValueError, UnicodeDecodeError):
        raise CompanionError(tr("Réponse du serveur invalide.", "Invalid server response.")) from None
    if not isinstance(data, dict):
        raise CompanionError(tr("Réponse du serveur invalide.", "Invalid server response."))
    return data


def check_server(origin: str, context=None) -> dict:
    request = Request(origin + "/api/native/health", headers={"Accept": "application/json"})
    try:
        with _opener(origin, context).open(request, timeout=12) as response:
            data = json.loads(response.read(16 * 1024).decode("utf-8"))
    except HTTPError as exc:
        raise CompanionError(tr(f"Le serveur a répondu avec le code HTTP {exc.code}.", f"The server returned HTTP {exc.code}."), status=exc.code) from None
    except (URLError, TimeoutError, ssl.SSLError, OSError) as exc:
        raise _connection_error(exc) from None
    except (ValueError, UnicodeDecodeError):
        raise CompanionError(tr("Réponse du serveur invalide.", "Invalid server response.")) from None
    if not isinstance(data, dict) or data.get("app") != "LibreGED NG" or data.get("native_protocol") != 1:
        raise CompanionError(tr("Ce serveur ne propose pas le protocole sécurisé du compagnon LibreGED.", "This server does not support the secure LibreGED Companion protocol."))
    return data


def _safe_filename(value: str) -> str:
    if not isinstance(value, str):
        raise CompanionError(tr("Nom de document invalide.", "Invalid document name."))
    name = value.replace("\\", "/").split("/")[-1].strip()
    if not name or name in (".", "..") or any(ord(c) < 32 for c in name):
        raise CompanionError(tr("Nom de document invalide.", "Invalid document name."))
    if len(name) > 220 or Path(name).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise CompanionError(tr("Ce type de document n'est pas autorisé pour l'ouverture native.", "This type of document cannot be opened in a local application."))
    return name


def _file_sha256(stream) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def _new_workdir(mode: str = "edit") -> Path:
    root = _cache_root() / "work"
    _private_mkdir(root)
    now = time.time()
    # Nettoyage opportuniste, uniquement des espaces de travail anciens.
    for candidate in root.glob("session-*"):
        try:
            if candidate.is_dir() and not candidate.is_symlink() and (candidate / ".disposable").is_file() and now - candidate.stat().st_mtime > 7 * 86400:
                shutil.rmtree(candidate, ignore_errors=True)
        except OSError:
            pass
    result = Path(tempfile.mkdtemp(prefix="session-", dir=root))
    _private_mkdir(result)
    if mode == "copy":
        (result / ".disposable").touch(mode=0o600)
    return result


def _mark_macro_file_as_downloaded(path: Path, origin: str) -> None:
    """Marque un .xlsm comme provenant d'Internet sous Windows.

    Zone.Identifier aide Office à appliquer l'Affichage protégé selon sa
    configuration. Ce marquage ne remplace pas les réglages de sécurité Office.
    Si le flux ADS ne peut pas être écrit, l'ouverture est refusée.
    """
    if sys.platform != "win32" or path.suffix.lower() != ".xlsm":
        return
    marker = Path(str(path) + ":Zone.Identifier")
    content = "[ZoneTransfer]\r\nZoneId=3\r\nHostUrl=" + origin + "\r\n"
    try:
        marker.write_text(content, encoding="utf-8")
    except OSError:
        raise CompanionError(tr("Windows n’a pas pu marquer ce classeur comme provenant du serveur. Pour éviter une ouverture sans protection, le compagnon ne l’a pas lancé.", "Windows could not mark this workbook as downloaded. To avoid opening it without protection, the companion has not opened it.")) from None


def _download_document(origin: str, claim: dict, destination: Path) -> None:
    token = claim.get("download_token")
    if not isinstance(token, str) or not TICKET_RE.fullmatch(token):
        raise CompanionError(tr("Autorisation de téléchargement invalide.", "Invalid download authorisation."))
    request = Request(
        origin + "/api/native/download",
        data=json.dumps({"download_token": token}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/octet-stream"},
        method="POST",
    )
    digest = hashlib.sha256()
    total = 0
    expected_size = claim.get("size")
    if type(expected_size) is not int or expected_size < 0 or expected_size > MAX_SIZE:
        raise CompanionError(tr("Taille de document non autorisée.", "Document size not allowed."))
    try:
        with _opener(origin).open(request, timeout=60) as response:
            declared = response.headers.get("Content-Length")
            if declared is not None and int(declared) != expected_size:
                raise CompanionError(tr("La taille du document reçue ne correspond pas à celle annoncée.", "The received document size does not match the announced size."))
            with destination.open("xb") as output:
                if os.name != "nt":
                    os.chmod(destination, 0o600)
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    total += len(block)
                    if total > MAX_SIZE or total > expected_size:
                        raise CompanionError(tr("Le document reçu dépasse la taille autorisée.", "The received document exceeds the permitted size."))
                    digest.update(block)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
    except HTTPError as exc:
        try:
            data = json.loads(exc.read(16 * 1024).decode("utf-8"))
            message = data.get("error", "")
        except Exception:
            message = ""
        raise CompanionError(_server_error(exc.code, message),status=exc.code) from None
    except (URLError, TimeoutError, ssl.SSLError, OSError) as exc:
        destination.unlink(missing_ok=True)
        raise _connection_error(exc) from None
    except (ValueError, CompanionError):
        destination.unlink(missing_ok=True)
        raise
    if total != expected_size or digest.hexdigest() != claim.get("sha256"):
        destination.unlink(missing_ok=True)
        raise CompanionError(tr("L'intégrité du document reçu n'a pas pu être vérifiée.", "The integrity of the received document could not be verified."))


def _open_with_default(path: Path) -> None:
    # The standalone network Companion remains usable as a single Python file.
    # Only the frozen integrated edition imports the shared packaging helper.
    env = None
    if getattr(sys, "frozen", False):
        from distribution_runtime import external_environment
        env = external_environment()
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        result = subprocess.run(
            ["/usr/bin/open", str(path)], stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=8, check=False, env=env
        )
        if result.returncode:
            raise CompanionError(tr("Aucune application compatible n'est associée à ce type de document sur ce Mac.", "No compatible application is associated with this document type on this Mac."))
    else:
        opener = shutil.which("xdg-open")
        if not opener:
            raise CompanionError(tr("xdg-open est absent. Installez les outils de bureau de votre distribution.", "xdg-open is missing. Install your distribution's desktop tools."))
        process = subprocess.Popen(
            [opener, str(path)], stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, env=env
        )
        try:
            code = process.wait(timeout=3)
            if code:
                raise CompanionError(tr("Aucune application compatible n'est associée à ce type de document sur ce poste.", "No compatible application is associated with this document type on this computer."))
        except subprocess.TimeoutExpired:
            # Le gestionnaire de bureau a transmis le fichier à l'application native.
            pass


def _commit_file(origin: str, token: str, path: Path) -> dict:
    parsed = urlsplit(origin)
    size = path.stat().st_size
    if size > MAX_SIZE:
        raise CompanionError(tr("Le document dépasse la limite de 250 Mo.", "The document exceeds the 250 MB limit."))
    headers = {
        "Content-Type": "application/octet-stream",
        "Content-Length": str(size),
        "X-LibreGED-Native-Write": token,
        "Connection": "close",
    }
    connection = None
    try:
        if parsed.scheme == "https":
            connection = http.client.HTTPSConnection(
                parsed.hostname, parsed.port or 443,
                context=_tls_context(origin), timeout=120
            )
        else:
            connection = http.client.HTTPConnection(
                parsed.hostname, parsed.port or 80, timeout=120
            )
        connection.putrequest("POST", "/api/native/commit", skip_host=True)
        connection.putheader("Host", parsed.netloc)
        for key, value in headers.items():
            connection.putheader(key, value)
        connection.endheaders()
        with path.open("rb") as source:
            while True:
                block = source.read(1024 * 1024)
                if not block:
                    break
                connection.send(block)
        response = connection.getresponse()
        body = response.read(32 * 1024)
        try:
            data = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {}
        if response.status < 200 or response.status >= 300:
            raise CompanionError(_server_error(response.status, data.get("error", "") if isinstance(data, dict) else ""),status=response.status)
        if not isinstance(data, dict) or not data.get("ok"):
            raise CompanionError(tr("Réponse d'enregistrement invalide.", "Invalid save response."))
        return data
    except CompanionError:
        raise
    except ssl.SSLError as exc:
        raise _connection_error(exc) from None
    except (OSError, http.client.HTTPException):
        raise CompanionError(tr("La connexion a été interrompue. Conservez votre copie locale et vérifiez l'état du document dans LibreGED avant de réessayer.", "The connection was interrupted. Keep your local copy and check the document in LibreGED before trying again.")) from None
    finally:
        if connection is not None:
            connection.close()


def _save_copy_dialog(path: Path, parent):
    from tkinter import filedialog
    destination = filedialog.asksaveasfilename(
        parent=parent, title=tr("Enregistrer une copie locale", "Save a local copy"),
        initialfile=path.name, defaultextension=path.suffix
    )
    if destination:
        shutil.copy2(path, destination)
        return Path(destination)
    return None


# Interface native légère : les fenêtres restent dans Tk, sans moteur Web additionnel.
LIGHT_PALETTE = {"bg": "#edf1f6", "surface": "#ffffff", "text": "#1c2938", "muted": "#526579", "accent": "#286eac", "accent_hover": "#205b91", "soft": "#f1f5f9", "line": "#d8e0e9", "danger": "#9e3038", "success": "#246b48"}

DARK_PALETTE = {"bg":"#151c27","surface":"#222d3b","text":"#f1f5f9","muted":"#b4c3d5","accent":"#286eac","accent_hover":"#205b91","soft":"#303e50","line":"#42536a","danger":"#ffb4ba","success":"#8cddb0"}
PALETTE = dict(LIGHT_PALETTE)


def _theme_preference():
    try:
        return 'dark' if json.loads(_language_file().read_text(encoding='utf-8')).get('theme')=='dark' else 'light'
    except (OSError,ValueError,TypeError,AttributeError): return 'light'



def _language_file() -> Path:
    return _config_root() / "preferences.json"


def _language_preference() -> str:
    try:
        pref = json.loads(_language_file().read_text(encoding="utf-8"))["language"]
        if pref in ("fr", "en"):
            return pref
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return "auto"


def _load_language() -> str:
    explicit = os.environ.get("LIBREGED_COMPANION_LANG", "")
    if explicit in ("fr", "en"):
        return explicit
    pref = _language_preference()
    if pref != "auto":
        return pref
    try:
        return "en" if (locale.getlocale()[0] or "").lower().startswith("en") else "fr"
    except (ValueError, TypeError):
        return "fr"


def _integrated_origin(origin: str, integrated: bool) -> bool:
    # Le navigateur externe ne transmet qu'une URI, jamais le mode stdin.
    # Ne pas utiliser une simple URI HTTP locale comme preuve de lancement intégré.
    if not integrated:
        return False
    try:
        parsed = urlsplit(origin)
        return parsed.scheme == "http" and ipaddress.ip_address(parsed.hostname).is_loopback
    except (ValueError, TypeError):
        return False


def _window(parent, title, size="640x400"):
    import tkinter as tk
    window = tk.Toplevel(parent)
    window.title(title)
    window.configure(bg=PALETTE["bg"])
    if size:
        window.geometry(size)
    if parent.winfo_viewable():
        window.transient(parent)
    try:
        window._logo = tk.PhotoImage(data=LOGO_PNG)
        window.iconphoto(True, window._logo)
    except tk.TclError:
        window._logo = None
    return window


def _panel(parent, bg=None, **options):
    import tkinter as tk
    return tk.Frame(parent, bg=bg or PALETTE["surface"], **options)


def _label(parent, text="", *, bold=False, size=10, color=None, bg=None, wrap=540, **options):
    import tkinter as tk
    from tkinter import font
    base = font.nametofont("TkDefaultFont", root=parent).actual()
    # Preserve the platform font family while giving the layout a clear hierarchy.
    label = tk.Label(parent, text=text, bg=bg or parent.cget("bg"), fg=color or PALETTE["text"],
                     font=(base["family"], size, "bold" if bold else "normal"),
                     anchor="w", justify="left", wraplength=wrap, **options)
    return label


def _rounded(canvas, x, y, w, h, radius, fill, outline=None):
    from math import cos, sin, radians
    r = min(radius, w/2, h/2)
    points=[]
    for cx,cy,start in [(x+w-r,y+r,-90),(x+w-r,y+h-r,0),(x+r,y+h-r,90),(x+r,y+r,180)]:
        for angle in range(start,start+91,5):
            points.extend((cx+r*cos(radians(angle)),cy+r*sin(radians(angle))))
    return canvas.create_polygon(points, fill=fill, outline=outline or fill, width=1)


def _button(parent, text, command, primary=False, danger=False, **options):
    import tkinter as tk
    from tkinter import font
    class RoundedButton(tk.Canvas):
        is_libreged_button = True
        def __init__(self):
            self.label = text
            self.state = options.pop('state', 'normal')
            self.hover = False
            self.focused = False
            self.pressed = False
            self.f = font.nametofont('TkDefaultFont', root=parent)
            super().__init__(parent, bg=parent.cget('bg'), highlightthickness=0, bd=0,
                             width=max(44,self.f.measure(text)+32), height=max(40,self.f.metrics('linespace')+20),
                             takefocus=1, cursor='hand2', **options)
            for event, callback in [('<Configure>', self.paint), ('<Enter>', self.enter), ('<Leave>', self.leave),
                                    ('<FocusIn>', self.focus_in), ('<FocusOut>', self.focus_out),
                                    ('<ButtonPress-1>', self.press), ('<ButtonRelease-1>', self.release),
                                    ('<space>', self.keyboard), ('<Return>', self.keyboard)]:
                self.bind(event,callback)
        def paint(self,event=None):
            self.delete('all')
            w,h=self.winfo_width(),self.winfo_height()
            if w<4 or h<4: return
            disabled=self.state=='disabled'
            bg=PALETTE['accent'] if primary else PALETTE['soft']
            if self.hover and not disabled: bg=PALETTE['accent_hover'] if primary else PALETTE['line']
            if disabled: bg=PALETTE['line']
            fg=PALETTE['muted'] if disabled else ('#ffffff' if primary else PALETTE['danger'] if danger else PALETTE['text'])
            _rounded(self,2,2,w-4,h-4,20,bg,PALETTE['text'] if self.focused else bg)
            self.create_text(w/2,h/2,text=self.label,font=self.f,fill=fg)
        def enter(self,e): self.hover=True; self.paint()
        def leave(self,e): self.hover=False; self.pressed=False; self.paint()
        def focus_in(self,e): self.focused=True; self.paint()
        def focus_out(self,e): self.focused=False; self.pressed=False; self.paint()
        def press(self,e):
            if self.state!='disabled': self.focus_set(); self.pressed=True
        def release(self,e):
            if self.pressed and 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height():
                self.pressed=False; self.invoke()
            self.pressed=False
        def keyboard(self,e): self.invoke(); return 'break'
        def invoke(self):
            if self.state!='disabled': return command()
        def cget(self,key):
            if key=='text': return self.label
            if key=='state': return self.state
            return super().cget(key)
        def configure(self,cnf=None,**kw):
            if isinstance(cnf,dict): kw={**cnf,**kw}; cnf=None
            if 'state' in kw:
                self.state=kw.pop('state'); self.configure(cursor='arrow' if self.state=='disabled' else 'hand2'); self.paint()
            if cnf is not None or kw: return super().configure(cnf,**kw)
            return super().configure()
        config=configure
    return RoundedButton()


def _card(parent, *, bg=None, expand=False, padx=0, pady=0, inset=(14, 8), radius=18):
    """Rounded surface with an ordinary Tk frame for accessible native controls."""
    import tkinter as tk
    color=bg or PALETTE['surface']
    canvas=tk.Canvas(parent,bg=parent.cget('bg'),bd=0,highlightthickness=0)
    canvas.pack(fill='both' if expand else 'x',expand=expand,padx=padx,pady=pady)
    inner=tk.Frame(canvas,bg=color)
    ix,iy = inset
    item=canvas.create_window(ix,iy,anchor='nw',window=inner)
    def draw(event=None):
        w,h=canvas.winfo_width(),canvas.winfo_height()
        if w<=2*ix or h<=2*iy: return
        canvas.delete('card')
        shape=_rounded(canvas,1,1,w-2,h-2,radius,color)
        canvas.addtag_withtag('card',shape); canvas.tag_lower(shape)
        canvas.itemconfigure(item,width=w-2*ix,height=max(1,h-2*iy))
    def measure(event=None):
        h=inner.winfo_reqheight()+2*iy
        w=inner.winfo_reqwidth()+2*ix
        if int(canvas.cget('height'))!=h or int(canvas.cget('width'))!=w:
            canvas.configure(height=h,width=w)
    canvas._lg_measure = measure
    inner.bind('<Configure>',measure); canvas.bind('<Configure>',draw)
    canvas.after_idle(measure)
    return inner


def _settle_layout(window):
    """Resolve nested canvas/frame requests before sizing a top-level window."""
    def measure_tree(widget):
        for child in widget.winfo_children():
            measure_tree(child)
        measure = getattr(widget, '_lg_measure', None)
        if measure is not None:
            measure()
    for _ in range(5):
        window.update_idletasks()
        measure_tree(window)
    window.update_idletasks()


def _entry(parent, **kw):
    import tkinter as tk
    return tk.Entry(parent, bg=PALETTE['soft'], fg=PALETTE['text'], insertbackground=PALETTE['text'],
                    relief='flat',bd=0,highlightthickness=1,highlightbackground=PALETTE['line'],
                    highlightcolor=PALETTE['accent'], **kw)


def _header(window, subtitle):
    import tkinter as tk
    header = _card(window, padx=14, pady=(10, 4))
    if getattr(window, "_logo", None):
        tk.Label(header, image=window._logo, bg=PALETTE["surface"]).pack(side="left", padx=(6, 10), pady=0)
    titles = _panel(header)
    titles.pack(side="left", fill="x", expand=True, padx=8, pady=4)
    _label(titles, APP_NAME, bold=True, size=14).pack(fill="x")
    _label(titles, subtitle, color=PALETTE["muted"], size=9).pack(fill="x", pady=(2, 0))
    return header


def _dialog(parent, title, message, choices, default=None, tone="normal"):
    """Modal accessible au clavier. Fermer/Echap ne confirme jamais une action."""
    import tkinter as tk
    window = _window(parent, title, size=None)
    window.resizable(False, False)
    _header(window, title)
    body = _card(window, expand=True, padx=14, pady=(0, 14))
    color = PALETTE["danger"] if tone == "error" else PALETTE["text"]
    _label(body, message, size=11, color=color, wrap=500).pack(fill="x", padx=18, pady=(18, 18))
    row = _panel(body)
    row.pack(fill="x", padx=18, pady=(0, 18))
    result = {"value": None}
    previous_grab = parent.grab_current()
    def finish(value=None):
        result["value"] = value
        window.destroy()
    focus = None
    for label, value, primary in choices:
        button = _button(row, label, lambda v=value: finish(v), primary=primary)
        button.pack(side="left", padx=(0, 8))
        if default == value:
            focus = button
    window.protocol("WM_DELETE_WINDOW", finish)
    window.bind("<Escape>", lambda event: finish())
    _settle_layout(window)
    window.wait_visibility()
    window.grab_set()
    (focus or window).focus_set()
    parent.wait_window(window)
    if previous_grab is not None and previous_grab.winfo_exists():
        previous_grab.grab_set()
    return result["value"]


class Dialogs:
    @staticmethod
    def askyesno(title, message, parent, default="no"):
        return _dialog(parent, title, message, [(tr("Non", "No"), False, False), (tr("Oui", "Yes"), True, default == "yes")], default=default == "yes") is True

    @staticmethod
    def askyesnocancel(title, message, parent, default="no"):
        return _dialog(parent, title, message, [(tr("Annuler", "Cancel"), None, False), (tr("Conserver", "Keep"), False, True), (tr("Supprimer", "Delete"), True, False)], default=False)

    @staticmethod
    def showinfo(title, message, parent):
        _dialog(parent, title, message, [(tr("Fermer", "Close"), True, True)], default=True)

    @staticmethod
    def showwarning(title, message, parent):
        Dialogs.showinfo(title, message, parent)

    @staticmethod
    def showerror(title, message, parent):
        _dialog(parent, title, message, [(tr("Fermer", "Close"), True, True)], default=True, tone="error")


def _trust_dialog(parent, origin, health):
    title = tr("Autoriser cette bibliothèque ?", "Allow this library?")
    connection = tr("Connexion HTTPS : certificat et nom vérifiés.", "HTTPS connection: certificate and name verified.") if urlsplit(origin).scheme == "https" else tr("Connexion locale sur cet ordinateur (HTTP).", "Local connection on this computer (HTTP).")
    message = tr("Autorisez uniquement une bibliothèque que vous connaissez.", "Only allow a library you recognise.") + f"\n\nLibreGED NG {health.get('version', '')}\n{origin}\n\n{connection}"
    return _dialog(parent, title, message, [(tr("Annuler", "Cancel"), None, False), (tr("Cette fois", "This time"), "once", False), (tr("Mémoriser", "Remember"), "always", True)], default=None)


def _certificate_setup(parent, origin):
    import tkinter as tk
    from tkinter import filedialog
    window = _window(parent, tr("Certificat privé", "Private certificate"), "680x530")
    window.minsize(620, 510)
    _header(window, tr("Établir la confiance pour une seule bibliothèque", "Establish trust for a single library"))
    body = _card(window, expand=True, padx=14, pady=(0, 14))
    _label(body, origin, bold=True, size=12).pack(fill="x", padx=16, pady=(14, 6))
    _label(body, tr("Demandez à votre administrateur le certificat PUBLIC au format PEM et son empreinte SHA-256, par un canal de confiance distinct. Ne sélectionnez jamais la clé privée. La vérification HTTPS et celle du nom restent obligatoires.", "Ask your administrator for the PUBLIC PEM certificate and its SHA-256 fingerprint through a separate trusted channel. Never select the private key. HTTPS and hostname verification remain mandatory."), wrap=550).pack(fill="x", padx=16, pady=(0, 10))
    filevar = tk.StringVar(master=window)
    file_row = _panel(body); file_row.pack(fill="x", padx=16, pady=4)
    _entry(file_row, textvariable=filevar).pack(side="left", fill="x", expand=True, ipady=5)
    def select_file():
        filename = filedialog.askopenfilename(parent=window, title=tr("Certificat public", "Public certificate"), filetypes=[("PEM / CRT / CER", "*.pem *.crt *.cer"), (tr("Tous les fichiers", "All files"), "*")])
        if filename:
            filevar.set(filename)
    _button(file_row, tr("Choisir…", "Choose…"), select_file).pack(side="right", padx=(8, 0))
    _label(body, tr("Empreinte SHA-256 communiquée par l’administrateur", "SHA-256 fingerprint provided by the administrator"), bold=True).pack(fill="x", padx=16, pady=(10, 4))
    fingerprint = _entry(body); fingerprint.pack(fill="x", padx=16, ipady=6)
    status = _label(body, "", color=PALETTE["danger"], wrap=550); status.pack(fill="x", padx=16, pady=(8, 0))
    result = {"ok": False}
    row = _panel(body); row.pack(side="bottom", fill="x", padx=16, pady=14)
    def apply():
        save.configure(state="disabled")
        status.config(text=tr("Vérification en cours…", "Verifying…"), fg=PALETTE["muted"])
        window.update_idletasks()
        try:
            configure_ca(origin, Path(filevar.get()), fingerprint.get())
        except (CompanionError, OSError, ValueError) as exc:
            status.config(text=str(exc), fg=PALETTE["danger"])
            save.configure(state="normal")
            return
        result["ok"] = True
        window.destroy()
    _button(row, tr("Annuler", "Cancel"), window.destroy).pack(side="left")
    save = _button(row, tr("Vérifier et enregistrer", "Verify and save"), apply, primary=True); save.pack(side="right")
    window.protocol("WM_DELETE_WINDOW", window.destroy)
    window.bind("<Escape>", lambda e: window.destroy())
    window.wait_visibility(); previous = parent.grab_current(); window.grab_set(); parent.wait_window(window)
    if previous is not None and previous.winfo_exists(): previous.grab_set()
    return result["ok"]


def _settings(parent):
    import tkinter as tk
    from tkinter import ttk
    window = _window(parent, tr("Paramètres", "Settings"), size=None)
    _header(window, tr("Bibliothèques autorisées et langue", "Allowed libraries and language"))
    footer = _panel(window, bg=PALETTE["bg"])
    footer.pack(side="bottom", fill="x", padx=20, pady=(3, 5))
    _label(footer, APP_NAME + " " + VERSION, color=PALETTE["muted"], size=9).pack(side="left")
    _button(footer, tr("Fermer", "Close"), window.destroy, primary=True).pack(side="right")
    body = _panel(window, bg=PALETTE["bg"]); body.pack(fill="both", expand=True, padx=14, pady=(4, 0))
    def section(expand=False):
        frame = _card(body, expand=expand, pady=(0, 6))
        return frame
    libraries = section(True)
    _label(libraries, tr("Bibliothèques mémorisées", "Remembered libraries"), bold=True, size=12).pack(fill="x", padx=4, pady=(0, 5))
    _label(libraries, tr("Retirer une bibliothèque efface son autorisation et son éventuel certificat privé, sans toucher aux documents.", "Removing a library clears its permission and any private certificate without affecting documents."), wrap=550).pack(fill="x", padx=16)
    listframe = _card(libraries, bg=PALETTE["soft"], expand=True, padx=4, pady=5, inset=(8, 4), radius=12)
    listbox = tk.Listbox(listframe, height=2, exportselection=False, relief="flat", bd=0,
        bg=PALETTE["soft"], fg=PALETTE["text"], selectbackground=PALETTE["accent"], selectforeground="white",
        highlightthickness=1, highlightbackground=PALETTE["soft"], highlightcolor=PALETTE["accent"], activestyle="none")
    scroll = ttk.Scrollbar(listframe, orient="vertical", command=listbox.yview)
    listbox.configure(yscrollcommand=scroll.set)
    
    listbox.pack(fill="both", expand=True, padx=3, pady=1)
    actions = _panel(libraries); actions.pack(fill="x", padx=16, pady=(0, 2))
    count_label = _label(actions, "", color=PALETTE["muted"], size=9)
    count_label.pack(side="left", fill="x", expand=True)
    origins = []
    def refresh():
        origins[:] = sorted(configured_origins())
        listbox.delete(0, "end")
        for origin in origins:
            suffix = tr("  • certificat privé", "  • private certificate") if _ca_record(origin).exists() else ""
            listbox.insert("end", origin + suffix)
        if len(origins)>2:
            scroll.pack(side="right",fill="y",before=listbox)
        else: scroll.pack_forget()
        count_label.configure(text=tr(f"{len(origins)} bibliothèque" + ("s" if len(origins) != 1 else ""), f"{len(origins)} " + ("library" if len(origins) == 1 else "libraries")) if origins else tr("Aucune bibliothèque mémorisée", "No remembered libraries"))
    def remove():
        selected = listbox.curselection()
        if not selected:
            Dialogs.showwarning(APP_NAME, tr("Sélectionnez une bibliothèque.", "Select a library."), parent=window)
            return
        origin = origins[selected[0]]
        if Dialogs.askyesno(tr("Retirer la bibliothèque ?", "Remove the library?"), origin, parent=window):
            try:
                forget_origin(origin); refresh()
                if address.get() == origin: address.set("")
            except OSError as exc:
                Dialogs.showerror(APP_NAME, str(exc), parent=window)
    address = tk.StringVar(master=window)
    def selected_address(event=None):
        selected = listbox.curselection()
        if selected:
            origin = origins[selected[0]]
            address.set(origin if urlsplit(origin).scheme == "https" else "")
    listbox.bind("<<ListboxSelect>>", selected_address)
    _button(actions, tr("Retirer", "Remove"), remove, danger=True).pack(side="right")
    cert = section()
    _label(cert, tr("Certificats HTTPS", "HTTPS certificates"), bold=True, size=12).pack(fill="x", padx=4, pady=(0, 4))
    _label(cert, tr("Uniquement pour les serveurs utilisant un certificat privé.", "Only for servers using a private certificate."), color=PALETTE["muted"]).pack(fill="x", padx=16, pady=(0, 4))
    _label(cert, tr("Adresse HTTPS (port inclus si nécessaire)", "HTTPS address (include port if needed)"), size=9).pack(fill="x", padx=16)
    field = _card(cert, bg=PALETTE["soft"], padx=4, pady=(3, 5), inset=(10, 4), radius=12)
    _entry(field, textvariable=address).pack(fill="x", ipady=5)
    def add():
        origin = address.get().strip()
        if not origin:
            Dialogs.showwarning(APP_NAME, tr("Saisissez l’adresse de votre bibliothèque.", "Enter your library address."), parent=window)
            return
        try:
            origin = validate_server_origin(origin)
            if urlsplit(origin).scheme != "https":
                raise CompanionError(tr("Une adresse HTTPS est nécessaire.", "An HTTPS address is required."))
            if _certificate_setup(window, origin):
                refresh()
                address.set(origin)
        except CompanionError as exc:
            Dialogs.showerror(APP_NAME, str(exc), parent=window)
    row = _panel(cert); row.pack(fill="x", padx=16, pady=(0, 2))
    _button(row, tr("Configurer un certificat…", "Configure a certificate…"), add).pack(side="right")
    language = section()
    _label(language, tr("Langue", "Language"), bold=True, size=12).pack(fill="x", padx=4, pady=(0, 3))
    langrow = _panel(language); langrow.pack(fill="x", padx=8, pady=(0, 4))
    def set_pref(key,value):
        try:
            try: prefs=json.loads(_language_file().read_text(encoding='utf-8'))
            except (OSError,ValueError): prefs={}
            if not isinstance(prefs,dict): prefs={}
            prefs[key]=value
            _atomic_private_json(_language_file(),prefs)
        except OSError as exc:
            Dialogs.showerror(APP_NAME,str(exc),parent=window)
            return False
        return True
    def segments(parent, choices, selected, key):
        row=_panel(parent); row.pack(fill='x',pady=2)
        def render(value, focus=False):
            for child in row.winfo_children(): child.destroy()
            def choose(v):
                if set_pref(key,v): render(v, focus=True)
            for label,v in choices:
                button=_button(row,label,lambda v=v:choose(v),primary=v==value)
                button.pack(side='left',expand=True,fill='x',padx=2)
                if focus and v==value: button.focus_set()
        render(selected)
    segments(langrow,[(tr('Système','System'),'auto'),('Français','fr'),('English','en')],_language_preference(),'language')
    _label(langrow,tr('Apparence · langue et thème appliqués à la prochaine ouverture','Appearance · language and theme applied on next opening'),bold=True,size=9).pack(fill='x',pady=(4,2))
    segments(langrow,[(tr('Clair','Light'),'light'),(tr('Sombre','Dark'),'dark')],_theme_preference(),'theme')
    refresh()
    window.protocol("WM_DELETE_WINDOW", window.destroy)
    window.bind("<Escape>", lambda e: window.destroy())
    _settle_layout(window)
    width = max(660, window.winfo_reqwidth())
    height = window.winfo_reqheight()
    window.minsize(width, height)
    window.geometry(f"{width}x{height}")
    window.wait_visibility(); previous = parent.grab_current(); window.grab_set(); parent.wait_window(window)
    if previous is not None and previous.winfo_exists(): previous.grab_set()


def run_gui(uri: str, integrated: bool = False) -> int:
    try:
        import tkinter as tk
    except Exception:
        raise CompanionError(tr("Tkinter est nécessaire pour afficher les choix du compagnon. Installez le module Tk de Python.", "Tkinter is required to display the companion interface. Install Python's Tk module.")) from None

    root = tk.Tk()
    root.withdraw()
    workdir = None
    document = None
    try:
        origin, ticket = parse_protocol_uri(uri)
        try:
            health = check_server(origin)
        except CertificateTrustError as exc:
            choice = _dialog(root, tr("Certificat HTTPS non reconnu", "Untrusted HTTPS certificate"), str(exc) + "\n\n" + origin + "\n\n" + tr("Si votre administrateur utilise un certificat privé, vous pouvez le configurer pour cette bibliothèque uniquement.", "If your administrator uses a private certificate, you can configure it for this library only."), [(tr("Annuler", "Cancel"), None, False), (tr("Configurer…", "Configure…"), "setup", False)], default=None, tone="error")
            if choice == "setup" and _certificate_setup(root, origin):
                Dialogs.showinfo(APP_NAME, tr("Certificat vérifié et enregistré. Revenez dans LibreGED et demandez une nouvelle ouverture du document.", "Certificate verified and saved. Return to LibreGED and request a new document opening."), parent=root)
            return 1
        if not _integrated_origin(origin, integrated) and origin not in trusted_origins():
            choice = _trust_dialog(root, origin, health)
            if choice not in ("once", "always"):
                return 1
            if choice == "always":
                trust_origin(origin)

        claim = _json_request(origin, "/api/native/claim", {"ticket": ticket})
        filename = _safe_filename(claim.get("filename"))
        if Path(filename).suffix.lower() == ".xlsm":
            warning = tr("Ce classeur Excel peut contenir des macros VBA. Votre application peut les exécuter selon ses réglages. N’ouvrez ce fichier que si vous faites confiance à sa provenance. N’activez pas les macros sans les avoir vérifiées.\n\nSouhaitez-vous poursuivre ?", "This Excel workbook may contain VBA macros. Your application may run them depending on its settings. Only open this file if you trust its source. Do not enable macros without verifying them.\n\nDo you want to continue?")
            if not Dialogs.askyesno(tr("Classeur Excel avec macros", "Excel workbook with macros"), warning, parent=root):
                return 1
        mode = claim.get("mode")
        if mode not in ("copy", "edit"):
            raise CompanionError(tr("Mode d'ouverture non reconnu.", "Unknown opening mode."))
        if mode == "edit" and not claim.get("write_token"):
            raise CompanionError(tr("Le serveur n'a pas fourni d'autorisation de modification.", "The server did not grant permission to edit."))

        workdir = _new_workdir(mode)
        document = workdir / filename
        _download_document(origin, claim, document)
        _mark_macro_file_as_downloaded(document, origin)
        try:
            _open_with_default(document)
        except Exception:
            shutil.rmtree(workdir, ignore_errors=True)
            raise

        window = _window(root, APP_NAME, "720x540")
        window.minsize(620, 510)
        _header(window, tr("Consultation d’une copie", "Viewing a copy") if mode == "copy" else tr("Modification d’un document", "Editing a document"))
        body = _card(window, expand=True, padx=14, pady=(0, 14))
        filecard = _card(body, bg=PALETTE["soft"], padx=4, pady=(8, 10), inset=(10, 4), radius=14)
        _label(filecard, filename, bold=True, size=13, wrap=540).pack(fill="x", padx=14, pady=(12, 4))
        _label(filecard, tr("Ouvert dans votre application habituelle", "Opened in your usual application"), color=PALETTE["success"], bg=PALETTE["soft"]).pack(fill="x", padx=14, pady=(0, 12))
        message = tr("Une copie temporaire est ouverte. L’original dans la GED reste intact.", "A temporary copy is open. The original in the library remains unchanged.") if mode == "copy" else tr("Modifiez votre document dans votre application, puis enregistrez-le normalement. Revenez ici pour confirmer l’enregistrement dans LibreGED.", "Edit your document in your application and save it as usual. Return here to confirm saving it in LibreGED.")
        _label(body, message, wrap=580).pack(fill="x", padx=16, pady=(0, 8))
        connection = tr("Connexion locale · aucun accès Internet nécessaire", "Local connection · no Internet access needed") if urlsplit(origin).scheme == "http" else tr("Connexion HTTPS · certificat et nom vérifiés", "HTTPS connection · certificate and name verified")
        _label(body, connection, color=PALETTE["muted"], size=9).pack(fill="x", padx=16, pady=(0, 4))
        status = _label(body, tr("Copie locale protégée · aucune synchronisation automatique", "Protected local copy · no automatic synchronisation"), color=PALETTE["muted"], wrap=580)
        status.pack(fill="x", padx=16, pady=(0, 10))
        footer = _panel(body); footer.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        _label(footer, APP_NAME + " " + VERSION, color=PALETTE["muted"], size=9).pack(side="left")
        _button(footer, tr("Paramètres", "Settings"), lambda: _settings(window)).pack(side="right")
        buttons = _panel(body); buttons.pack(side="bottom", fill="x", padx=16, pady=(0, 10))

        def finish(delete_temp=False):
            if delete_temp:
                try:
                    shutil.rmtree(workdir)
                except OSError:
                    Dialogs.showwarning(tr("Copie conservée", "Copy kept"), tr("Le fichier temporaire n’a pas pu être supprimé. Fermez le document dans votre application, puis supprimez-le depuis le dossier temporaire du compagnon.", "The temporary file could not be removed. Close it in your application and then delete it from the companion's temporary folder."), parent=window)
            window.destroy()
            root.destroy()

        def finish_prompt():
            if mode == "edit":
                try:
                    with document.open("rb") as stream:
                        current_hash = _file_sha256(stream)
                except OSError:
                    current_hash = None
                if current_hash is None or current_hash != synced_hash["value"]:
                    if Dialogs.askyesno(tr("Modifications non confirmées", "Unconfirmed changes"), tr("Votre copie contient des modifications non confirmées. Elle sera conservée dans le dossier privé du compagnon. Vous pouvez aussi l’enregistrer ailleurs. Fermer cette fenêtre ?", "Your working copy contains unconfirmed changes. It will be kept in the companion's private folder. You can also save it elsewhere. Close this window?"), default="no", parent=window):
                        finish(False)
                    return
            delete_temp = Dialogs.askyesnocancel(tr("Copie temporaire", "Temporary copy"), tr("Fermez d’abord le document dans votre application habituelle. Souhaitez-vous conserver ou supprimer la copie locale ?", "Close the document in your usual application first. Would you like to keep or delete the local copy?"), default="no", parent=window)
            if delete_temp is not None:
                finish(delete_temp)

        def save_local():
            try:
                saved = _save_copy_dialog(document, window)
                if saved:
                    status.config(text=tr(f"Copie locale enregistrée : {saved}", f"Local copy saved: {saved}"), fg=PALETTE["success"])
            except OSError as exc:
                Dialogs.showerror(APP_NAME, tr("Impossible d’enregistrer la copie locale.", "Unable to save the local copy.") + "\n" + str(exc), parent=window)

        synced_hash = {"value": claim["sha256"]}
        if mode == "edit":
            write_token = {"value": claim["write_token"]}
            def commit():
                save_button.config(state="disabled")
                status.config(text=tr("Envoi sécurisé et vérification du document serveur…", "Sending securely and checking the server document…"), fg=PALETTE["muted"])
                window.update_idletasks()
                try:
                    result = _commit_file(origin, write_token["value"], document)
                    write_token["value"] = result.get("write_token", "")
                    synced_hash["value"] = result.get("sha256", synced_hash["value"])
                    if not result.get("changed"):
                        message = tr("Aucune modification détectée. Le document serveur est inchangé.", "No changes detected. The server document is unchanged.")
                    elif result.get("indexing") == "queued":
                        message = tr("Modifications enregistrées. La version précédente est conservée ; la reconstruction de l’index a été relancée.", "Changes saved. The previous version is kept; index rebuilding has been restarted.")
                    elif result.get("indexing") == "failed":
                        message = tr("Modifications enregistrées et version précédente conservée, mais la réindexation a échoué.", "Changes saved and previous version kept, but reindexing failed.")
                    else:
                        message = tr("Modifications enregistrées dans LibreGED. La version précédente est conservée et l’index est à jour.", "Changes saved in LibreGED. The previous version is kept and the index is up to date.")
                    status.config(text=message, fg=PALETTE["success"])
                    Dialogs.showinfo(APP_NAME, message, parent=window)
                except (CompanionError, OSError) as exc:
                    status.config(text=str(exc), fg=PALETTE["danger"])
                    if getattr(exc, "status", None) in (401, 403, 409, 410):
                        write_token["value"] = ""
                    Dialogs.showerror(tr("Enregistrement impossible", "Unable to save"), str(exc), parent=window)
                finally:
                    save_button.config(state="normal" if write_token["value"] else "disabled")
            save_button = _button(buttons, tr("Enregistrer les modifications dans la GED", "Save changes in LibreGED"), commit, primary=True)
            save_button.pack(fill="x", pady=(0, 8))
        secondary = _panel(buttons); secondary.pack(fill="x")
        _button(secondary, tr("Enregistrer une copie ailleurs…", "Save a copy elsewhere…"), save_local).pack(side="left")
        _button(secondary, tr("Terminer", "Finish"), finish_prompt).pack(side="right")
        window.protocol("WM_DELETE_WINDOW", finish_prompt)
        window.lift()
        window.focus_force()
        root.mainloop()
        return 0
    finally:
        try:
            root.destroy()
        except Exception:
            pass


def main(argv=None) -> int:
    global LANG
    LANG = _load_language()
    PALETTE.update(DARK_PALETTE if _theme_preference()=="dark" else LIGHT_PALETTE)
    argv = list(sys.argv[1:] if argv is None else argv)
    integrated = argv == ['--stdin-ticket']
    if integrated:
        argv = [sys.stdin.read(8193)]
        if len(argv[0]) > 8192:
            return 2
    if argv == ['--settings']:
        try:
            import tkinter as tk
            root = tk.Tk(); root.withdraw()
            try:
                _settings(root)
            finally:
                root.destroy()
            return 0
        except Exception as exc:
            print(f"{APP_NAME} : {exc}", file=sys.stderr)
            return 1
    if len(argv) != 1:
        print("Usage : companion.py 'libreged://open?...' | --settings", file=sys.stderr)
        return 2
    try:
        return run_gui(argv[0], integrated=integrated)
    except Exception as exc:
        try:
            import tkinter as tk
            root = tk.Tk(); root.withdraw()
            Dialogs.showerror(APP_NAME, str(exc), parent=root)
            root.destroy()
        except Exception:
            print(f"{APP_NAME} : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
