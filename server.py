#!/usr/bin/env python3
"""Serveur local LibreGED NG : bibliothèque standard Python uniquement."""
import argparse
from collections import deque
from contextlib import ExitStack
from datetime import datetime
from email.utils import formatdate
import getpass
import errno
import hashlib
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import ipaddress
import importlib.util
import json
import logging
from logging.handlers import RotatingFileHandler
import mimetypes
import os
from pathlib import Path
import secrets
import signal
import ssl
import stat
import sys
import shutil
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlparse,parse_qs,quote
from extraction import TEXT_EXT,OFFICE_EXT,IMAGE_EXT,extract_text
from storage import Store,BadPath,StorageUnavailable
from access_control import AccessControl
from runtime_profile import ProfileLock, installed_data, installed_root, save_profile, load_profile, write_profile
from setup_profile import AdminCredential, tls_context, valid_hostname
from network_security import LoginThrottle, host_allowed
from setup_wizard import run_setup
from browser_launch import open_browser
from distribution_runtime import companion_command, external_environment, frozen, hidden_process_options, office_executable
from scanner_support import list_scanners, acquire_scan, ScannerError

BASE=Path(__file__).resolve().parent
# PyInstaller macOS bundles link data from Frameworks to Resources.
WEB=(BASE/'web').resolve()
MAX_UPLOAD=250*1024*1024
MAX_BODY=8*1024*1024
MAX_BACKUP_IMPORT=4*1024*1024*1024
MAX_DOWNLOAD_RANGE=16*1024*1024
APP_VERSION='1.0.0'
MAX_NATIVE_SIZE=MAX_UPLOAD
NATIVE_TICKET_TTL=90
NATIVE_WRITE_TTL=4*60*60
NATIVE_MAX_ACTIVE=500
NATIVE_OPEN_EXTS=frozenset({
    '.pdf','.doc','.docx','.xls','.xlsx','.xlsm','.ppt','.pptx',
    '.odt','.ods','.odp','.rtf','.txt','.csv','.md','.eml',
    '.jpg','.jpeg','.png','.gif','.bmp','.tif','.tiff','.webp'
})

def legal_documents():
    """Only immutable distribution notices, never user/profile paths."""
    documents=[]
    for name in ('LICENSE','THIRD_PARTY_NOTICES.md'):
        source=BASE/name
        if source.is_file():documents.append((name,source))
    legal=(BASE/'legal').resolve()
    if legal.is_dir():
        for source in sorted(legal.rglob('*')):
            name=source.name.lower()
            # Collector prefixes notices with an integer; metadata is not exposed.
            label=name.split('-',1)[-1] if name.split('-',1)[0].isdigit() else name
            if not label.startswith(('license','licence','copying','notice','copyright','python-license')):continue
            if source.is_file() and source.resolve().is_relative_to(legal):
                documents.append((source.relative_to(legal).as_posix(),source))
    return documents

class AppError(Exception):
    def __init__(self,code,message):self.code=code;self.message=message

from backup_service import BackupService, WriteBarrier
from activation import Activation, active_data

class Application:
    def __init__(self,root,data,password=None,*,isolated_log=False):
        resolved_root=Path(root).expanduser().resolve()
        resolved_data=Path(data).expanduser().resolve()
        if resolved_data.is_relative_to(resolved_root) or WEB.is_relative_to(resolved_root):
            raise ValueError('Sécurité : le dossier de données et le code de LibreGED doivent rester en dehors de la bibliothèque partagée')
        self.data=resolved_data;self.data.mkdir(parents=True,exist_ok=True)
        self.log=logging.Logger('LibreGED') if isolated_log else logging.getLogger('LibreGED');self.log.setLevel(logging.INFO)
        self._isolated_log=isolated_log
        self.activation=None
        self.log.propagate=False
        if not self.log.handlers:
            fh=RotatingFileHandler(self.data/'libreged.log',maxBytes=2*1024*1024,backupCount=3,encoding='utf-8')
            fh.setFormatter(logging.Formatter('%(asctime)s %(levelname)-7s [%(threadName)s] %(message)s'))
            self.log.addHandler(fh)
            sh=logging.StreamHandler();sh.setFormatter(logging.Formatter('%(levelname)s %(message)s'));self.log.addHandler(sh)
        self.store=Store(root,self.data,self.log)
        self.access=AccessControl(self.store,self.log)
        self.password=password
        self.allowed_host=None
        self.auth_lock=threading.RLock()
        self.sessions={}
        self.throttle=LoginThrottle()
        self.managed_admin=False
        self.cache=self.data/'cache';self.cache.mkdir(exist_ok=True)
        self.convert_lock=threading.Lock()
        self.scan_lock=threading.Lock()
        # Capacités natives à durée courte : aucune donnée de ticket n'est persistée.
        self.native_local_launch=False
        self.native_lock=threading.RLock()
        self.native_tickets={}
        self.native_downloads={}
        self.native_writes={}
        self.native_versions=self.data/'native-versions'
        self.native_versions.mkdir(mode=0o700,parents=True,exist_ok=True)
        try:
            if os.name!='nt':os.chmod(self.native_versions,0o700)
        except OSError:pass
        self.network=bool(password)
        self.secure=False
        self.backup_gate=WriteBarrier()
        self.backups=BackupService(self)
    def close_logs(self):
        if self._isolated_log:
            for handler in list(self.log.handlers):
                self.log.removeHandler(handler);handler.close()
    def create_session(self,username='admin'):
        token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(24)
        with self.auth_lock:
            now=time.time()
            self.sessions={k:v for k,v in self.sessions.items() if v[1]>now}
            self.sessions[token]=(csrf,now+12*3600,username)
        return token,csrf
    def revoke_user(self,username):
        with self.auth_lock:
            self.sessions={token:value for token,value in self.sessions.items() if value[2]!=username}
    def remove_session(self,cookie_str):
        cookie=SimpleCookie()
        try:cookie.load(cookie_str);token=cookie['libreged_sid'].value
        except (KeyError,ValueError):return
        with self.auth_lock:self.sessions.pop(token,None)
    def get_session(self,cookie_str):
        cookie=SimpleCookie()
        try:cookie.load(cookie_str);token=cookie['libreged_sid'].value
        except (KeyError,ValueError):return None
        with self.auth_lock:
            value=self.sessions.get(token)
            if value and value[1]>time.time():
                profile=None if value[2]=='admin' else self.access.profile_for(value[2])
                if value[2]=='admin' or profile and profile['enabled']:
                    return value
        return None
    def has_live_session(self,csrf,username):
        now=time.time()
        with self.auth_lock:
            return any(
                value[1]>now and value[2]==username and secrets.compare_digest(value[0],csrf)
                for value in self.sessions.values()
            )
    def convert(self,source):
        """Compatibilité avec le moteur initial (retourne le chemin PDF ou None)."""
        return self.convert_detailed(source)[0]

    def convert_detailed(self,source):
        """Conversion Office à la demande dans un profil LibreOffice temporaire isolé.

        Retourne (chemin PDF, raison utilisateur). La raison contient uniquement
        un état générique : aucun chemin système ni sortie de processus exposés.
        """
        office=office_executable()
        if not office:
            return None,'LibreOffice est absent sur la machine qui exécute LibreGED. Installez LibreOffice, puis relancez LibreGED.'
        try:
            st=source.stat()
            if st.st_size>120*1024*1024:
                return None,'Fichier Office trop volumineux pour l’aperçu intégré (limite de 120 Mo). Le téléchargement reste possible.'
        except OSError as exc:
            self.log.warning('Office : fichier illisible %s : %s',source.name,exc)
            return None,'Lecture du document impossible. Vérifiez les droits d’accès.'
        digest=hashlib.sha256(f'{source}:{st.st_size}:{st.st_mtime_ns}'.encode()).hexdigest()
        output=self.cache/(digest+'.pdf')
        if output.is_file() and output.stat().st_size>5:return output,''
        with self.convert_lock:
            if output.is_file() and output.stat().st_size>5:return output,''
            with tempfile.TemporaryDirectory(prefix='libreged-office-') as temp:
                dest=Path(temp)/'out';dest.mkdir()
                profile=Path(temp)/'lo_profile';profile.mkdir()
                cmd=[office,'-env:UserInstallation='+profile.as_uri(),'--headless',
                     '--nodefault','--norestore','--convert-to','pdf',
                     '--outdir',str(dest),str(source)]
                self.log.info('Conversion Office demandée : %s',source.name)
                try:
                    result=subprocess.run(cmd,capture_output=True,text=True,
                                          timeout=60,check=False,env=external_environment(),**hidden_process_options())
                    pdf=dest/(source.stem+'.pdf')
                    if not pdf.is_file():
                        candidates=list(dest.glob('*.pdf'))
                        if len(candidates)==1:pdf=candidates[0]
                    valid=pdf.is_file() and pdf.stat().st_size>5
                    if valid:
                        with pdf.open('rb') as file:valid=file.read(5)==b'%PDF-'
                    if result.returncode!=0 or not valid:
                        detail=((result.stderr or '')+' '+(result.stdout or '')).strip()[:800]
                        self.log.warning('Conversion Office échouée %s (code %s) : %s',
                                         source.name,result.returncode,detail or 'pas de PDF généré')
                        return None,'La conversion PDF a échoué. Le document peut être corrompu, chiffré ou incompatible ; consultez les journaux LibreGED.'
                    shutil.copyfile(pdf,output)
                    self.log.info('Aperçu PDF Office créé : %s (%d octets)',source.name,output.stat().st_size)
                    return output,''
                except subprocess.TimeoutExpired:
                    self.log.warning('Conversion Office : délai de 60 s dépassé (%s)',source.name)
                    return None,'Conversion interrompue après 60 secondes. Le document est peut-être trop complexe.'
                except OSError as exc:
                    self.log.warning('Conversion Office : erreur système %s : %s',source.name,exc)
                    return None,'LibreOffice ne peut pas démarrer ou écrire l’aperçu. Vérifiez l’installation et les permissions.'

def sha256_file(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()


class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    server_version='LibreGED-NG'
    sys_version=''
    def log_message(self,format,*args):
        if args and str(args[1] if len(args)>1 else '').startswith('5'):
            self.server.app.log.warning('Erreur HTTP côté serveur (client %s)',self.client_address[0])
    @property
    def app(self):return self.server.app
    def _native_transport(self):
        # Sur un réseau, le compagnon ne reçoit jamais de capacité sur HTTP en clair.
        if self.app.network and not self.app.secure:
            raise AppError(403,'L’ouverture native exige une connexion HTTPS valide. Le compagnon refuse HTTP en mode réseau.')
        if not self.app.network:
            try:
                if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                    raise AppError(403,'Le mode autonome autorise le compagnon uniquement en local.')
            except ValueError:
                raise AppError(403,'Adresse locale non valide.')

    def _native_prune(self):
        now=time.time()
        with self.app.native_lock:
            for table in (self.app.native_tickets,self.app.native_downloads,self.app.native_writes):
                for key,value in list(table.items()):
                    if value.get('expires',0)<=now or (table is self.app.native_writes and value.get('revoked')):
                        table.pop(key,None)

    def _native_origin(self):
        scheme='https' if self.app.secure else 'http'
        host=self.headers.get('Host','')
        if not host or any(c in host for c in ('\\r','\\n','/','\\\\','@')):
            raise AppError(400,'Origine LibreGED non valide.')
        return scheme+'://'+host

    def _native_version_manifest(self,version_id):
        if not isinstance(version_id,str) or len(version_id)!=32 or any(c not in '0123456789abcdef' for c in version_id):
            raise AppError(400,'Identifiant de version invalide.')
        manifest_path=self.app.native_versions/(version_id+'.json')
        content_path=self.app.native_versions/(version_id+'.bin')
        try:
            manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        except (OSError,ValueError):
            raise AppError(404,'Version précédente introuvable.')
        if manifest.get('id')!=version_id or not content_path.is_file():
            raise AppError(404,'Version précédente introuvable.')
        return manifest,content_path

    def _native_save_version(self,target,relative,username,reason):
        version_id=secrets.token_hex(16)
        binary=self.app.native_versions/(version_id+'.bin')
        manifest_path=self.app.native_versions/(version_id+'.json')
        try:
            shutil.copy2(target,binary)
            if os.name!='nt':os.chmod(binary,0o600)
            info={
                'id':version_id,
                'path':relative,
                'filename':target.name,
                'created_at':datetime.now().astimezone().isoformat(timespec='seconds'),
                'created_by':username,
                'reason':reason,
                'size':binary.stat().st_size,
                'sha256':sha256_file(binary)
            }
            temporary=self.app.native_versions/(version_id+'.json.tmp')
            temporary.write_text(json.dumps(info,ensure_ascii=False),encoding='utf-8')
            if os.name!='nt':os.chmod(temporary,0o600)
            os.replace(temporary,manifest_path)
            return info
        except OSError as exc:
            binary.unlink(missing_ok=True)
            manifest_path.unlink(missing_ok=True)
            raise AppError(507,'Impossible de sauvegarder la version précédente. Le document original n’a pas été modifié.') from exc

    def _native_atomic_copy(self,source,target):
        temporary=target.parent/('.libreged-native-'+secrets.token_hex(12)+target.suffix)
        try:
            with Path(source).open('rb') as inp,temporary.open('xb') as out:
                shutil.copyfileobj(inp,out,1024*1024)
                out.flush()
                os.fsync(out.fileno())
            try:
                shutil.copystat(target,temporary,follow_symlinks=False)
            except OSError:
                try:os.chmod(temporary,stat.S_IMODE(target.stat().st_mode))
                except OSError:pass
            # Le contenu vient d'être remplacé : l'horodatage doit provoquer
            # une réindexation même si la taille du fichier est identique.
            os.utime(temporary,None)
            os.replace(temporary,target)
        finally:
            temporary.unlink(missing_ok=True)

    def _native_ticket(self):
        self._native_transport()
        data=self.parse_json()
        relative=self.app.store.rel(data.get('path',''))
        mode=data.get('mode')
        launch=data.get('launch_local',False)
        lang=data.get('lang')
        if lang is not None and lang not in ('fr','en'):raise AppError(400,'Langue invalide.')
        if not isinstance(launch,bool):raise AppError(400,'Option de lancement invalide.')
        if launch and (self.app.network or not self.app.native_local_launch):
            raise AppError(403,'Le lancement intégré est réservé au poste autonome.')
        if mode not in ('copy','edit'):
            raise AppError(400,'Mode d’ouverture invalide.')
        self.require_read(relative)
        target=self.app.store.safe(relative)
        if not target.is_file():
            raise AppError(400,'Sélectionnez un document.')
        if target.suffix.lower() not in NATIVE_OPEN_EXTS:
            raise AppError(415,'Ce type de fichier n’est pas autorisé pour l’ouverture native.')
        if mode=='edit':
            self.require_admin()
        stat_result=target.stat()
        if stat_result.st_size>MAX_NATIVE_SIZE:
            raise AppError(413,'Document trop volumineux pour le compagnon (250 Mo maximum).')
        baseline=sha256_file(target)
        session=self.app.get_session(self.headers.get('Cookie',''))
        if not session:
            raise AppError(401,'La session LibreGED a expiré. Reconnectez-vous.')
        csrf,expires,username=session
        token=secrets.token_urlsafe(32)
        key=hashlib.sha256(token.encode('ascii')).hexdigest()
        self._native_prune()
        with self.app.native_lock:
            if len(self.app.native_tickets)>=NATIVE_MAX_ACTIVE:
                raise AppError(429,'Trop de demandes d’ouverture en attente. Réessayez dans quelques instants.')
            self.app.native_tickets[key]={
                'path':relative,'mode':mode,'username':username,'csrf':csrf,
                'sha256':baseline,'size':stat_result.st_size,
                'mtime_ns':stat_result.st_mtime_ns,'expires':time.time()+NATIVE_TICKET_TTL
            }
        origin=self._native_origin()
        if launch and not self.app.secure:
            # Le canal intégré est lancé exclusivement sur l’adresse locale réellement liée,
            # et non sur un port ou un nom d’hôte fourni par la requête du navigateur.
            origin=f'http://127.0.0.1:{self.server.server_address[1]}'
        uri='libreged://open?server='+quote(origin,safe='')+'&ticket='+quote(token,safe='')
        if launch:
            try:
                env=os.environ.copy()
                if lang is not None:env['LIBREGED_COMPANION_LANG']=lang
                process=subprocess.Popen(companion_command(BASE),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,env=env,**hidden_process_options())
                try:
                    process.stdin.write(uri.encode('utf-8'))
                    process.stdin.close()
                finally:
                    threading.Thread(target=process.wait,daemon=True).start()
            except OSError:
                with self.app.native_lock:self.app.native_tickets.pop(key,None)
                raise AppError(503,'Impossible de lancer l’ouverture locale. Vérifiez Python et Tkinter.')
            return self.json({'launched':True,'expires_in':NATIVE_TICKET_TTL})
        return self.json({'uri':uri,'expires_in':NATIVE_TICKET_TTL})

    def _native_claim(self):
        self._native_transport()
        data=self.parse_json()
        token=data.get('ticket')
        if not isinstance(token,str) or len(token)>128:
            raise AppError(400,'Ticket natif invalide.')
        key=hashlib.sha256(token.encode('utf-8')).hexdigest()
        with self.app.native_lock:
            entry=self.app.native_tickets.pop(key,None)
        if not entry or entry['expires']<=time.time():
            raise AppError(410,'Cette autorisation a expiré ou a déjà été utilisée. Relancez l’ouverture depuis LibreGED.')
        if not self.app.has_live_session(entry['csrf'],entry['username']):
            raise AppError(401,'La session LibreGED a été fermée. Relancez l’ouverture.')
        self._principal=entry['username']
        self.require_read(entry['path'])
        if entry['mode']=='edit':self.require_admin()
        target=self.app.store.safe(entry['path'])
        if not target.is_file() or target.suffix.lower() not in NATIVE_OPEN_EXTS:
            raise AppError(404,'Document indisponible.')
        if target.stat().st_size>MAX_NATIVE_SIZE or sha256_file(target)!=entry['sha256']:
            raise AppError(409,'Le document a changé depuis la demande. Relancez l’ouverture.')
        download_token=secrets.token_urlsafe(32)
        download_key=hashlib.sha256(download_token.encode('ascii')).hexdigest()
        self._native_prune()
        with self.app.native_lock:
            if len(self.app.native_downloads)>=NATIVE_MAX_ACTIVE:
                raise AppError(429,'Trop de téléchargements natifs en attente. Réessayez.')
            self.app.native_downloads[download_key]={**entry,'expires':time.time()+NATIVE_TICKET_TTL}
        write_token=None
        if entry['mode']=='edit':
            write_token=secrets.token_urlsafe(32)
            write_key=hashlib.sha256(write_token.encode('ascii')).hexdigest()
            with self.app.native_lock:
                if len(self.app.native_writes)>=NATIVE_MAX_ACTIVE:
                    self.app.native_downloads.pop(download_key,None)
                    raise AppError(429,'Trop de sessions de modification natives en attente. Réessayez.')
                self.app.native_writes[write_key]={
                    **entry,'baseline_sha256':entry['sha256'],
                    'expires':time.time()+NATIVE_WRITE_TTL,'busy':False
                }
        return self.json({
            'download_token':download_token,'write_token':write_token,
            'filename':target.name,'mode':entry['mode'],
            'size':entry['size'],'sha256':entry['sha256']
        })

    def _native_download(self):
        self._native_transport()
        data=self.parse_json()
        token=data.get('download_token')
        if not isinstance(token,str) or len(token)>128:
            raise AppError(400,'Autorisation de téléchargement invalide.')
        key=hashlib.sha256(token.encode('utf-8')).hexdigest()
        with self.app.native_lock:
            entry=self.app.native_downloads.pop(key,None)
        if not entry or entry['expires']<=time.time():
            raise AppError(410,'Autorisation de téléchargement expirée ou déjà utilisée.')
        if not self.app.has_live_session(entry['csrf'],entry['username']):
            raise AppError(401,'La session LibreGED a été fermée.')
        self._principal=entry['username']
        self.require_read(entry['path'])
        target=self.app.store.safe(entry['path'])
        if not target.is_file() or sha256_file(target)!=entry['sha256']:
            raise AppError(409,'Le document a changé. Relancez l’ouverture depuis LibreGED.')
        return self.send_file(target,'application/octet-stream',download=True)

    def _native_commit(self):
        self._native_transport()
        token=self.headers.get('X-LibreGED-Native-Write','')
        if not token or len(token)>128:
            raise AppError(401,'Autorisation de modification absente.')
        key=hashlib.sha256(token.encode('utf-8')).hexdigest()
        with self.app.native_lock:
            entry=self.app.native_writes.get(key)
            if not entry or entry['expires']<=time.time():
                self.app.native_writes.pop(key,None)
                raise AppError(410,'Autorisation de modification expirée. Rouvrez le document depuis LibreGED.')
            if entry.get('busy'):
                raise AppError(409,'Un enregistrement est déjà en cours.')
            entry['busy']=True
        temporary=None
        remove_token=False
        try:
            if self.headers.get('Content-Type','').split(';')[0]!='application/octet-stream':
                raise AppError(415,'Le compagnon doit transmettre un fichier binaire.')
            try:size=int(self.headers.get('Content-Length','-1'))
            except ValueError:raise AppError(400,'Taille de fichier incorrecte.')
            if size<0 or size>MAX_NATIVE_SIZE:
                raise AppError(413,'Fichier trop volumineux (250 Mo maximum).')
            if not self.app.has_live_session(entry['csrf'],entry['username']):
                remove_token=True
                raise AppError(401,'La session LibreGED a été fermée. Reconnectez-vous.')
            self._principal=entry['username']
            try:
                self.require_admin()
                self.require_read(entry['path'])
            except AppError as exc:
                if getattr(exc,'code',0) in (401,403):remove_token=True
                raise
            target=self.app.store.safe(entry['path'])
            if not target.is_file() or target.suffix.lower() not in NATIVE_OPEN_EXTS:
                raise AppError(404,'Document indisponible.')
            if sha256_file(target)!=entry['baseline_sha256']:
                remove_token=True
                raise AppError(409,'Le document sur le serveur a été modifié depuis son ouverture. Aucune modification locale n’a été envoyée.')
            temporary=target.parent/('.libreged-native-upload-'+secrets.token_hex(12)+target.suffix)
            digest=hashlib.sha256()
            remaining=size
            with temporary.open('xb') as output:
                while remaining:
                    block=self.rfile.read(min(remaining,1024*1024))
                    if not block:raise AppError(400,'Transfert interrompu. Le document serveur reste inchangé.')
                    output.write(block);digest.update(block);remaining-=len(block)
                output.flush();os.fsync(output.fileno())
            new_hash=digest.hexdigest()
            with self.app.store.lock:
                # Deuxième contrôle juste avant le remplacement : protège aussi
                # contre une modification arrivée pendant le transfert.
                if sha256_file(target)!=entry['baseline_sha256']:
                    remove_token=True
                    raise AppError(409,'Le document a changé pendant le transfert. Le serveur n’a pas été écrasé.')
                if new_hash==entry['baseline_sha256']:
                    version=None
                else:
                    version=self._native_save_version(target,entry['path'],entry['username'],'native-edit')
                    try:
                        shutil.copystat(target,temporary,follow_symlinks=False)
                    except OSError:
                        try:os.chmod(temporary,stat.S_IMODE(target.stat().st_mode))
                        except OSError:pass
                    os.utime(temporary,None)
                    os.replace(temporary,target);temporary=None
                    indexing=self._native_reindex(entry['path'])
                if new_hash==entry['baseline_sha256']:
                    indexing='unchanged'
                new_token=secrets.token_urlsafe(32)
                new_key=hashlib.sha256(new_token.encode('ascii')).hexdigest()
                with self.app.native_lock:
                    self.app.native_writes.pop(key,None)
                    self.app.native_writes[new_key]={
                        **entry,'baseline_sha256':new_hash,'expires':time.time()+NATIVE_WRITE_TTL,'busy':False
                    }
                self.app.log.info('Document mis à jour via compagnon : %s par %s',entry['path'],entry['username'])
                return self.json({
                    'ok':True,'changed':new_hash!=entry['baseline_sha256'],
                    'sha256':new_hash,'write_token':new_token,
                    'previous_version_saved':bool(version),
                    'indexing':indexing
                })
        finally:
            if temporary is not None:temporary.unlink(missing_ok=True)
            with self.app.native_lock:
                current=self.app.native_writes.get(key)
                if current:
                    if remove_token:self.app.native_writes.pop(key,None)
                    else:current['busy']=False

    def _move_native_versions(self,old_path,new_path):
        old_path=self.app.store.rel(old_path)
        new_path=self.app.store.rel(new_path)
        for manifest_path in self.app.native_versions.glob('*.json'):
            try:
                item=json.loads(manifest_path.read_text(encoding='utf-8'))
                current=item.get('path','')
                if current==old_path or current.startswith(old_path+'/'):
                    moved=new_path+current[len(old_path):]
                    item['path']=moved
                    item['filename']=moved.rsplit('/',1)[-1]
                    temporary=manifest_path.with_suffix('.json.tmp')
                    temporary.write_text(json.dumps(item,ensure_ascii=False),encoding='utf-8')
                    if os.name!='nt':os.chmod(temporary,0o600)
                    os.replace(temporary,manifest_path)
            except (OSError,ValueError):
                self.app.log.exception('Historique de version non déplacé avec %s',manifest_path.name)

    def _native_reindex(self,relative):
        try:
            self.app.store.index_file(relative)
            return 'updated'
        except Exception:
            self.app.log.exception('Réindexation unitaire impossible après opération native : %s',relative)
            try:
                self.app.store.index()
                return 'queued'
            except Exception:
                self.app.log.exception('Reconstruction complète de l’index impossible après opération native : %s',relative)
                return 'failed'

    def _native_versions(self,relative):
        self.require_admin()
        rel=self.app.store.rel(relative)
        self.require_read(rel)
        target=self.app.store.safe(rel)
        if not target.is_file():raise AppError(400,'Sélectionnez un document.')
        items=[]
        for manifest_path in self.app.native_versions.glob('*.json'):
            try:
                item=json.loads(manifest_path.read_text(encoding='utf-8'))
                if item.get('path')==rel and (self.app.native_versions/(item.get('id','')+'.bin')).is_file():
                    items.append({k:item.get(k) for k in ('id','created_at','created_by','reason','size')})
            except (OSError,ValueError):continue
        items.sort(key=lambda item:item.get('created_at') or '',reverse=True)
        return self.json({'items':items,'current_sha256':sha256_file(target)})

    def _native_restore(self,data):
        self.require_admin()
        rel=self.app.store.rel(data.get('path',''))
        self.require_read(rel)
        target=self.app.store.safe(rel)
        if not target.is_file() or target.suffix.lower() not in NATIVE_OPEN_EXTS:
            raise AppError(404,'Document indisponible.')
        expected_current=data.get('current_sha256')
        if not isinstance(expected_current,str) or len(expected_current)!=64 or any(c not in '0123456789abcdef' for c in expected_current):
            raise AppError(400,'Empreinte du document courant invalide.')
        if sha256_file(target)!=expected_current:
            raise AppError(409,'Le document a changé depuis l’affichage de l’historique. Actualisez puis recommencez.')
        manifest,version_file=self._native_version_manifest(data.get('id',''))
        if manifest.get('path')!=rel or sha256_file(version_file)!=manifest.get('sha256'):
            raise AppError(404,'La version précédente est invalide ou ne correspond pas à ce document.')
        with self.app.store.lock:
            if sha256_file(target)!=expected_current:
                raise AppError(409,'Le document a changé pendant la restauration. Aucune version n’a été remplacée.')
            self._native_save_version(target,rel,self.current_user(),'before-restore')
            self._native_atomic_copy(version_file,target)
            indexing=self._native_reindex(rel)
        self.app.log.info('Version précédente restaurée : %s (%s)',rel,manifest['id'])
        return self.json({'ok':True,'indexing':indexing,'item':self.app.store.info(target,self.app.store.root)})

    def _headers(self,status=200,length=None,ctype='application/json; charset=utf-8',extra=None):
        self.send_response(status)
        self.send_header('Content-Type',ctype)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','SAMEORIGIN')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        if ctype.startswith('text/html'):
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; frame-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        if length is not None:self.send_header('Content-Length',str(length))
        if extra:
            for k,v in extra.items():self.send_header(k,str(v))
        self.end_headers()
    def json(self,obj,status=200,extra=None):
        body=json.dumps(obj,ensure_ascii=False).encode('utf-8')
        self._headers(status,len(body),extra=extra)
        self.wfile.write(body)
    def fail(self,status,message):
        # A rejected request may still have an unread body. Never interpret it as a new request.
        self.close_connection=True
        self.json({'error':message},status,extra={'Connection':'close'})
    def qs(self,name,default=''):
        return parse_qs(urlparse(self.path).query,keep_blank_values=True).get(name,[default])[0]
    def _host_allowed(self):
        values=self.headers.get_all('Host', [])
        # Companion 0.1.43 sends two identical Host headers on commit.
        if self.command=='POST' and urlparse(self.path).path=='/api/native/commit' and len(values)==2 and values[0]==values[1]:
            values=values[:1]
        return host_allowed(values, self.app.network, self.app.allowed_host)
    def _origin_ok(self):
        origin=self.headers.get('Origin')
        if not origin:return True
        try:
            u=urlparse(origin)
            return u.scheme==('https' if self.app.secure else 'http') and u.netloc==self.headers.get('Host','')
        except ValueError:return False
    def session(self):
        session=self.app.get_session(self.headers.get('Cookie',''))
        if session:return session
        if not self.app.network:
            addr=ipaddress.ip_address(self.client_address[0])
            if addr.is_loopback:
                token,csrf=self.app.create_session()
                return (csrf,time.time()+3600),token
        raise AppError(401,'Authentification requise')
    def current_user(self):
        return getattr(self,'_principal',None) or 'admin'
    def require_admin(self):
        if self.current_user()!='admin':raise AppError(403,'Réservé à l’administrateur')
    def require_deposit(self,folder):
        rel=self.app.store.rel(folder)
        if not self.app.access.can_deposit(self.current_user(),rel):
            self.app.log.warning('Dépôt refusé : utilisateur=%s dossier=%s',self.current_user(),rel)
            raise AppError(403,'Dépôt interdit dans ce dossier')

    def require_read(self,relative):
        rel=self.app.store.rel(relative)
        if not self.app.access.can_read(self.current_user(),rel):
            self.app.log.warning('Accès refusé : utilisateur=%s dossier=%s',self.current_user(),rel)
            raise AppError(403,'Accès interdit à ce dossier')
    def need_auth(self,write=False):
        session=self.session()
        if isinstance(session,tuple) and len(session)==2 and isinstance(session[1],str):
            # Session locale initialisée automatiquement
            self._new_cookie=session[1]
            value=session[0]
        else:value=session
        self._principal=value[2] if len(value)>2 else 'admin'
        if write and self.headers.get('X-LibreGED-CSRF','')!=value[0]:
            raise AppError(403,'Jeton de sécurité invalide')
        return value
    def _cookie_headers(self,token):
        return {'Set-Cookie':f'libreged_sid={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200'+ ('; Secure' if self.app.secure else '')}
    def parse_json(self):
        try:size=int(self.headers.get('Content-Length','0'))
        except ValueError:raise AppError(400,'Taille de requête incorrecte')
        if size<0 or size>MAX_BODY:raise AppError(413,'Requête trop volumineuse')
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise AppError(415,'Format JSON requis')
        try:return json.loads(self.rfile.read(size))
        except (ValueError,UnicodeDecodeError):raise AppError(400,'JSON invalide')
    def run_safe(self,method):
        with self.server.maintenance.request() as allowed:
            if not allowed:
                try:self.fail(503,'Maintenance : changement de bibliothèque / Maintenance: switching library')
                except OSError:pass
                return
            self._run_safe(method)
    def _run_safe(self,method):
        self._new_cookie=None
        self._principal=None
        try:
            if not self._host_allowed():raise AppError(403,'Nom d’hôte non autorisé')
            if method=='POST' and not self._origin_ok():raise AppError(403,'Origine non autorisée')
            path=urlparse(self.path).path
            if path.startswith('/api/') and path not in ('/api/native/health','/api/logout'):
                self.app.store.check_storage()
            if method=='GET':self.handle_get()
            elif urlparse(self.path).path=='/api/logout':self.handle_post()
            else:
                with self.app.backup_gate.request() as allowed:
                    if not allowed:
                        raise AppError(503,'Sauvegarde en cours. Réessayez après sa fin.')
                    self.handle_post()
        except AppError as exc:self.fail(exc.code,exc.message)
        except StorageUnavailable as exc:self.fail(503,str(exc))
        except (BadPath,ValueError,IsADirectoryError,NotADirectoryError) as exc:self.fail(400,str(exc))
        except FileNotFoundError:self.fail(404,'Fichier ou dossier introuvable')
        except FileExistsError:self.fail(409,'Un élément porte déjà ce nom')
        except PermissionError:self.fail(403,'Droits insuffisants sur le disque')
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Le client (souvent le navigateur) a fermé la connexion : ce n'est pas
            # une erreur applicative, ne pas tenter de renvoyer une réponse HTTP.
            pass
        except Exception:
            rid=secrets.token_hex(4)
            self.app.log.exception('Erreur inattendue [%s] %s',rid,self.path.split('?')[0])
            try:self.fail(500,'Erreur interne. Référence : '+rid)
            except OSError:pass
    def do_GET(self):self.run_safe('GET')
    def do_POST(self):self.run_safe('POST')
    def handle_get(self):
        path=urlparse(self.path).path
        if not path.startswith('/api/'):
            return self.static(path)
        if path=='/api/native/health':
            return self.json({'app':'LibreGED NG','version':APP_VERSION,'native_protocol':1})
        if path=='/api/bootstrap':
            token=None
            try:
                value=self.need_auth();token=self._new_cookie
            except AppError as exc:
                if exc.code==401:
                    return self.json({'auth':False,'network':self.app.network},401)
                raise
            return self.json({'auth':True,'network':self.app.network,'csrf':value[0],'root':str(self.app.store.root) if self.current_user()=='admin' else 'Bibliothèque partagée','user':self.app.access.profile_for(self.current_user()) | {'admin':self.current_user()=='admin'},'version':APP_VERSION,'job':self.app.store.job if self.current_user()=='admin' else {},'features':{'native_local_launch':self.app.native_local_launch and not self.app.network,'libreoffice':bool(office_executable()),'pdftotext':bool(shutil.which('pdftotext')),'scanner':bool(shutil.which('scanimage')),'scan_pdf':bool(shutil.which('img2pdf')),'legacy_extractors':{name:bool(shutil.which(name)) for name in ('antiword','catdoc','xls2csv','catppt','unrtf')}}},extra=self._cookie_headers(token) if token else None)
        self.need_auth()
        if path=='/api/legal':
            return self.json({'documents':[{'id':i,'title':title} for i,(title,_) in enumerate(legal_documents())]})
        if path=='/api/legal/document':
            documents=legal_documents()
            index=self.qs('id')
            if not index.isascii() or not index.isdigit() or len(index)>8 or int(index)>=len(documents):
                raise AppError(404,'Licence introuvable / License not found')
            title,source=documents[int(index)]
            try:
                with source.open('rb') as stream: raw=stream.read(2*1024*1024+1)
            except OSError:raise AppError(404,'Licence indisponible / License unavailable')
            if len(raw)>2*1024*1024:raise AppError(413,'Notice trop volumineuse / Notice too large')
            return self.json({'title':title,'text':raw.decode('utf-8',errors='replace')})
        s=self.app.store
        if path=='/api/backups':
            self.require_admin();return self.json(self.app.backups.snapshot())
        if path=='/api/native/versions':
            return self._native_versions(self.qs('path'))
        if path=='/api/native/companion-package':
            package=BASE/'companion'/'LibreGED_Companion_v0.5.3.zip'
            if not package.is_file():raise AppError(404,'Paquet du compagnon indisponible.')
            return self.send_file(package,'application/zip',download=True)
        if path=='/api/list':
            rel=self.qs('path');self.require_read(rel)
            rules=self.app.access.access_rules()
            items=[item for item in s.listing(rel) if self.app.access.can_read(self.current_user(),item['path'],rules)]
            if self.current_user()=='admin':
                for item in items:
                    if item['folder']:item['restricted']=item['path'] in rules
            return self.json({'items':items})
        if path=='/api/search':
            rules=self.app.access.access_rules()
            allowed=lambda rel:self.app.access.can_read(self.current_user(),rel,rules)
            return self.json({'items':s.search(self.qs('q'),self.qs('tag'),allow_path=allowed)})
        if path=='/api/meta':
            p=self.qs('path');self.require_read(p);s.safe(p)
            return self.json({'meta':s.metadata(p)})
        if path=='/api/tags':
            rules=self.app.access.access_rules()
            stats=s.tag_stats(allow_path=lambda rel:self.app.access.can_read(self.current_user(),rel,rules))
            return self.json({'tags':[v['tag'] for v in stats],'stats':stats})
        if path=='/api/scanners':
            self.require_deposit(self.qs('folder'))
            return self.json({'devices':list_scanners(),'pdf':bool(shutil.which('img2pdf'))})
        if path=='/api/folder-access':
            self.require_admin()
            return self.json({'access':self.app.access.folder_access(self.qs('path'))})
        if path=='/api/profile':
            return self.json({'profile':self.app.access.profile_for(self.current_user()),
                              'admin_password_external':self.current_user()=='admin' and not self.app.managed_admin,
                              'admin_password_source':('profile' if self.app.managed_admin else 'environment' if self.app.network else 'local') if self.current_user()=='admin' else None})
        if path=='/api/avatar':
            requested=self.qs('username')
            if requested!=self.current_user():self.require_admin()
            picture=self.app.access.photo_for(requested)
            if not picture:raise AppError(404,'Photo non disponible')
            self._headers(200,len(picture),'image/png')
            return self.wfile.write(picture)
        if path=='/api/users':
            self.require_admin()
            return self.json({'users':self.app.access.users()})
        if path=='/api/trash':self.require_admin();return self.json({'items':s.trash_items()})
        if path=='/api/job':self.require_admin();return self.json({'job':dict(s.job)})
        if path=='/api/stats':self.require_admin();return self.json({'stats':s.stats()})
        if path=='/api/logs':
            self.require_admin()
            log=self.app.data/'libreged.log'
            if not log.exists():return self.json({'lines':[]})
            with log.open('rb') as f:
                f.seek(max(0,log.stat().st_size-80000))
                lines=f.read().decode('utf-8','replace').splitlines()[-180:]
            return self.json({'lines':lines})
        if path=='/api/preview':
            self.require_read(self.qs('path'))
            p=s.safe(self.qs('path'))
            if not p.is_file():raise AppError(400,'Veuillez sélectionner un document')
            ext=p.suffix.lower();rel=self.qs('path')
            if ext=='.pdf':return self.json({'kind':'pdf','url':'/api/file?path='+quote(rel),'office':False})
            if ext in IMAGE_EXT:return self.json({'kind':'image','url':'/api/file?path='+quote(rel)})
            if ext in OFFICE_EXT:
                # Permet de basculer volontairement vers le texte extrait sans
                # lancer une nouvelle conversion LibreOffice.
                if self.qs('text')=='1':
                    value=extract_text(p)[:1_000_000]
                    if value:
                        return self.json({'kind':'text','text':value,'message':'Affichage du texte extrait du document. La mise en page originale n’est pas reproduite.'})
                    return self.json({'kind':'unsupported','message':'Aucun texte exploitable dans ce document.',
                                      'reason':'Ce format n’a pas d’extracteur texte disponible ou son contenu est protégé.'})
                pdf,reason=self.app.convert_detailed(p)
                if pdf:return self.json({'kind':'pdf','url':'/api/converted?path='+quote(rel),'office':True})
                try:value=extract_text(p)[:1_000_000]
                except Exception as exc:
                    self.app.log.warning('Extraction secours impossible %s : %s',p.name,exc)
                    value=''
                if value:
                    return self.json({'kind':'text','text':value,
                                      'message':'Aperçu texte de secours (sans mise en page). '+reason})
                return self.json({'kind':'unsupported','message':'Aperçu Office non disponible.',
                                  'reason':reason+' Aucun texte ne peut être extrait de ce fichier.'})
            if ext in TEXT_EXT or ext=='.eml':
                value=extract_text(p)
                if value:return self.json({'kind':'text','text':value[:1_000_000]})
            return self.json({'kind':'unsupported','message':'Aucun aperçu intégré disponible pour ce format. Le téléchargement reste possible.'})
        if path=='/api/converted':
            self.require_read(self.qs('path'))
            p=s.safe(self.qs('path'))
            if p.suffix.lower() not in OFFICE_EXT:raise AppError(400,'Type non pris en charge')
            pdf,reason=self.app.convert_detailed(p)
            if pdf is None:raise AppError(404,reason or 'Conversion indisponible')
            return self.send_file(pdf,'application/pdf',download=False)
        if path=='/api/file':
            self.require_read(self.qs('path'))
            p=s.safe(self.qs('path'))
            if not p.is_file():raise AppError(404,'Document introuvable')
            ext=p.suffix.lower();inline=(ext=='.pdf' or ext in IMAGE_EXT) and self.qs('download')!='1'
            mime=('application/pdf' if ext=='.pdf' else mimetypes.guess_type(p.name)[0] or 'application/octet-stream') if inline else 'application/octet-stream'
            return self.send_file(p,mime,download=not inline)
        if path=='/api/metadata-export':
            self.require_admin()
            with s._connect() as c:
                rows=[dict(x) for x in c.execute('SELECT * FROM meta')]
            content=json.dumps({'format':'LibreGED-Web-meta-v1','metadata':rows},ensure_ascii=False,indent=2).encode('utf-8')
            self._headers(200,len(content),'application/json; charset=utf-8',{'Content-Disposition':'attachment; filename="libreged-metadonnees.json"'})
            return self.wfile.write(content)
        raise AppError(404,'Adresse API inconnue')
    def send_file(self,p,mime,download=False):
        size=p.stat().st_size
        start=0;end=size-1;status=200
        range_hdr=self.headers.get('Range','')
        if range_hdr.startswith('bytes='):
            try:
                value=range_hdr[6:]
                if ',' in value:raise ValueError()
                l,r=value.split('-',1)
                if l:
                    start=int(l);end=min(end,int(r)) if r else end
                else:
                    length=int(r);start=max(0,size-length)
                if start>size-1 or start<0 or end<start:raise ValueError()
                end=min(end,start+MAX_DOWNLOAD_RANGE-1)
                status=206
            except (ValueError,OverflowError):raise AppError(416,'Plage de lecture invalide')
        disposition='attachment' if download else 'inline'
        safe_name=p.name.replace('"','').replace('\r','').replace('\n','')
        extra={'Accept-Ranges':'bytes','Content-Disposition':f"{disposition}; filename*=UTF-8''{quote(safe_name)}"}
        if status==206:extra['Content-Range']=f'bytes {start}-{end}/{size}'
        length=end-start+1 if size else 0
        self._headers(status,length,mime,extra)
        with p.open('rb') as f:
            f.seek(start)
            while length>0:
                block=f.read(min(length,131072))
                if not block:break
                self.wfile.write(block);length-=len(block)
    def static(self,path):
        if path=='/':path='/index.html'
        if path in ('/setup.html','/setup.js','/setup.css'):raise AppError(404,'Ressource introuvable')
        web=WEB.resolve()
        p=(web/path.lstrip('/')).resolve()
        if not p.is_relative_to(web) or not p.is_file():raise AppError(404,'Ressource introuvable')
        if p.suffix.lower() not in ('.html','.css','.js','.png','.ico','.svg','.webp','.webmanifest'):raise AppError(404,'Type de ressource non autorisé')
        mime=('application/manifest+json' if p.suffix.lower()=='.webmanifest' else mimetypes.guess_type(str(p))[0] or 'application/octet-stream')
        content=p.read_bytes()
        self._headers(200,len(content),mime+('; charset=utf-8' if p.suffix in ('.html','.css','.js') else ''))
        self.wfile.write(content)
    def handle_post(self):
        path=urlparse(self.path).path
        # Les routes natives utilisent des capacités aléatoires à usage limité,
        # jamais les cookies ou mots de passe du navigateur.
        if path=='/api/native/claim':return self._native_claim()
        if path=='/api/native/download':return self._native_download()
        if path=='/api/native/commit':return self._native_commit()
        if path=='/api/login':
            if not self.app.network:raise AppError(403,'Connexion non nécessaire')
            data=self.parse_json()
            if not isinstance(data,dict):raise AppError(400,'Objet JSON requis')
            source=self.client_address[0]
            with self.app.auth_lock:
                password=data.get('password','')
                if not isinstance(password,str) or len(password)>256:password=''
                username=str(data.get('username') or 'admin').strip().lower()
                if self.app.throttle.blocked(source,username):
                    self.app.log.warning('Connexion temporairement limitée depuis %s',source)
                    raise AppError(429,'Trop de tentatives. Réessayez dans quelques minutes.')
                valid=(self.app.password.verify(password) if isinstance(self.app.password,AdminCredential) else secrets.compare_digest(password.encode('utf-8'),self.app.password.encode('utf-8'))) if username=='admin' else self.app.access.verify_login(username,password)
                if not valid:
                    self.app.throttle.failure(source,username)
                    self.app.log.warning('Échec authentification depuis %s',source)
                    raise AppError(401,'Mot de passe incorrect')
                self.app.throttle.success(source,username)
                token,csrf=self.app.create_session(username)
            self.app.log.info('Connexion autorisée : %s depuis %s',username,source)
            return self.json({'ok':True,'csrf':csrf},extra=self._cookie_headers(token))
        self.need_auth(write=True)
        if path=='/api/backups/import':
            self.require_admin()
            if self.app.network and not self.app.secure:raise AppError(403,'Import d’une sauvegarde : HTTPS requis / Backup import requires HTTPS')
            if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type','').split(';')[0]!='application/octet-stream':raise AppError(415,'Format de transfert invalide / Invalid transfer format')
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:raise AppError(400,'Taille invalide / Invalid size')
            if not 0<size<=MAX_BACKUP_IMPORT:raise AppError(413,'Import limité à 4 Gio / Import limited to 4 GiB')
            suffix=Path(self.qs('name')).suffix.lower()
            old_timeout=self.connection.gettimeout();self.connection.settimeout(15)
            try:archive=self.app.backups.import_archive(self.rfile,size,suffix)
            finally:self.connection.settimeout(old_timeout)
            return self.json({'archive':archive},201)
        if path=='/api/backups':
            self.require_admin();data=self.parse_json()
            if not isinstance(data,dict):raise AppError(400,'Objet JSON requis')
            if data.get('action')=='configure':
                if data.get('password') and self.app.network and not self.app.secure:raise AppError(403,'Mot de passe de sauvegarde : HTTPS requis / Backup password requires HTTPS')
                self.app.backups.configure(data)
            elif data.get('action')=='unlock':
                if self.app.network and not self.app.secure:raise AppError(403,'Mot de passe de sauvegarde : HTTPS requis / Backup password requires HTTPS')
                self.app.backups.unlock(data.get('password'),data.get('start',False))
            elif data.get('action')=='start':self.app.backups.start()
            elif data.get('action') in ('verify','restore','activate'):
                if data.get('password') and self.app.network and not self.app.secure:raise AppError(403,'Mot de passe de restauration : HTTPS requis / Recovery password requires HTTPS')
                self.app.backups.recover(data)
            else:raise AppError(400,'Action inconnue')
            return self.json(self.app.backups.snapshot())
        if path=='/api/native/ticket':return self._native_ticket()
        # Les contributeurs ne peuvent créer que des fichiers/dossiers dans les
        # branches visibles. Aucun remplacement, suppression, édition ni réglage.
        if path in ('/api/upload','/api/mkdir'):
            if path=='/api/upload':
                self.require_deposit(self.qs('folder'))
            else:
                # Vérifier le droit avant tout accès au disque.
                data=self.parse_json()
                with self.app.store.lock:
                    self.require_deposit(data.get('parent',''))
                    try:
                        item=self.app.store.mkdir(data.get('parent',''),data.get('name',''))
                    except PermissionError:
                        self.app.log.warning('Création de sous-dossier refusée par le stockage : utilisateur=%s dossier=%s',
                                             self.current_user(),data.get('parent',''))
                        raise AppError(403,'Le stockage refuse la création de sous-dossiers ici. Vérifier les permissions SMB/ACL du dossier parent sur le NAS.')
                    except OSError as exc:
                        if exc.errno==errno.EROFS:
                            raise AppError(403,'Le partage documentaire est en lecture seule : création de dossier impossible.')
                        raise
                return self.json({'item':item},201)
        if path=='/api/logout':
            self.app.remove_session(self.headers.get('Cookie',''))
            if self.app.network:self.app.log.info('Déconnexion : %s depuis %s',self.current_user(),self.client_address[0])
            return self.json({'ok':True},extra={'Set-Cookie':'libreged_sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict'+ ('; Secure' if self.app.secure else '')})
        s=self.app.store
        if path=='/api/profile':
            data=self.parse_json();action=data.get('action')
            if action=='profile':
                return self.json({'profile':self.app.access.update_profile(self.current_user(),data.get('profile'))})
            if action=='password':
                username=self.current_user()
                if username=='admin':
                    if not self.app.managed_admin or not self.app.secure:
                        raise AppError(403,'Mot de passe administrateur géré sur le serveur (LIBREGED_PASSWORD pour le mode historique)')
                    with self.app.auth_lock:
                        # Recheck the session after acquiring the lock: another change may have revoked it.
                        if not self.app.get_session(self.headers.get('Cookie','')):
                            raise AppError(401,'Reconnectez-vous.')
                        source=self.client_address[0]
                        if self.app.throttle.blocked(source,'admin'):
                            raise AppError(429,'Trop de tentatives. Réessayez dans quelques minutes.')
                        if not self.app.password.verify(data.get('old_password')):
                            self.app.throttle.failure(source,'admin')
                            self.app.log.warning('Échec modification du mot de passe administrateur depuis %s',source)
                            raise AppError(403,'Mot de passe actuel incorrect')
                        profile=load_profile(self.app.data)
                        credential=AdminCredential.create(data.get('new_password'))
                        profile['setup']['admin']=credential
                        write_profile(self.app.data,profile)
                        self.app.password=AdminCredential(credential)
                        self.app.revoke_user('admin')
                        self.app.throttle.success(source,'admin')
                        self.app.log.info('Mot de passe administrateur modifié ; sessions révoquées')
                    return self.json({'ok':True,'relogin':True})
                if not self.app.access.verify(username,data.get('old_password')):
                    raise AppError(403,'Mot de passe actuel incorrect')
                self.app.access.reset_password(username,data.get('new_password'))
                self.app.revoke_user(username)
                return self.json({'ok':True,'relogin':True})
            raise AppError(400,'Modification du profil inconnue')
        if path=='/api/users':
            self.require_admin()
            data=self.parse_json();action=data.get('action')
            if action=='create':
                if data.get('display_name') is not None and data.get('display_name')!='':
                    self.app.access.checked_display_name(data['display_name'])
                try:name=self.app.access.create_user(data.get('username'),data.get('password'),data.get('role','reader'))
                except __import__('sqlite3').IntegrityError:raise AppError(409,'Ce compte existe déjà')
                if data.get('display_name'):
                    self.app.access.update_profile(name,{'display_name':data['display_name']})
                return self.json({'username':name},201)
            if action=='profile':
                name=data.get('username')
                return self.json({'profile':self.app.access.update_profile(name,data.get('profile'))})
            if action=='rename':
                old=data.get('username');new=self.app.access.rename_user(old,data.get('new_username'))
                self.app.revoke_user(old)
                return self.json({'username':new})
            if action=='enabled':
                self.app.access.set_enabled(data.get('username'),data.get('enabled'))
                self.app.revoke_user(data.get('username'))
                return self.json({'ok':True})
            if action=='unlock':
                self.app.access.unlock_user(data.get('username'))
                return self.json({'ok':True})
            if action=='role':
                self.app.access.set_role(data.get('username'),data.get('role'))
                self.app.revoke_user(data.get('username'))
                return self.json({'ok':True})
            if action=='password':
                self.app.access.reset_password(data.get('username'),data.get('password'))
                self.app.revoke_user(data.get('username'))
                return self.json({'ok':True})
            if action=='delete':
                self.app.access.delete_user(data.get('username'))
                self.app.revoke_user(data.get('username'))
                return self.json({'ok':True})
            raise AppError(400,'Action utilisateur inconnue')
        if path=='/api/folder-access':
            self.require_admin()
            data=self.parse_json()
            return self.json({'access':self.app.access.set_folder_access(data.get('path',''),data.get('restricted'),data.get('users',[]))})
        if path=='/api/scan':
            data=self.parse_json()
            folder=data.get('folder','')
            if not isinstance(folder,str):raise AppError(400,'Dossier invalide')
            device=data.get('device','')
            if not isinstance(device,str):raise AppError(400,'Scanner invalide')
            resolution=data.get('resolution',300)
            pages=data.get('pages',1)
            source_option=data.get('source','auto')
            color_mode=data.get('mode','auto')
            output_format=data.get('output','pdf')
            if type(resolution) is not int or resolution not in (150,200,300,600):
                raise AppError(400,'Résolution invalide')
            if type(pages) is not int or not 1 <= pages <= 20:
                raise AppError(400,'Nombre de pages invalide (1 à 20)')
            if source_option not in ('auto','flatbed','adf') or color_mode not in ('auto','color','gray','lineart'):
                raise AppError(400,'Options du scanner invalides')
            if output_format not in ('pdf','png'):
                raise AppError(400,'Format de fichier invalide')
            if pages > 1 and (source_option != 'adf' or output_format != 'pdf'):
                raise AppError(400,'Plusieurs pages nécessitent le chargeur ADF et le format PDF')
            with s.lock:
                self.require_deposit(folder)
                parent=s.safe(folder)
                if not parent.is_dir():raise AppError(400,'Dossier de destination introuvable')
            label=data.get('name','')
            if not isinstance(label,str):raise AppError(400,'Nom de fichier invalide')
            label=label.strip() or ('Numerisation-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
            if label.lower().endswith(('.png','.pdf')):label=label.rsplit('.',1)[0]
            s.validate_name(label+'.pdf')
            # Vérification préalable avant de faire consommer vingt pages au scanner.
            # Le contrôle final O_EXCL ci-dessous reste la garantie anti-écrasement.
            expected_suffix='.png' if output_format=='png' or not shutil.which('img2pdf') else '.pdf'
            with s.lock:
                self.require_deposit(folder)
                candidate=s.safe((s.rel(folder)+'/'+label+expected_suffix).lstrip('/'),True)
                if candidate.exists():raise AppError(409,'Un document porte déjà ce nom')
            if not self.app.scan_lock.acquire(blocking=False):
                raise AppError(409,'Une numérisation est déjà en cours')
            try:
                with tempfile.TemporaryDirectory(prefix='libreged-scan-',dir=self.app.data) as temporary:
                    folder_temp=Path(temporary)
                    try:
                        source=acquire_scan(device,folder_temp/'page.png',folder_temp/'page.pdf',resolution, pages=pages, source=source_option, mode=color_mode, output=output_format)
                    except ScannerError as error:
                        self.app.log.warning('Numérisation échouée : %s',error)
                        raise AppError(422,str(error)) from None
                    filename=label+source.suffix
                    s.validate_name(filename)
                    with s.lock:
                        self.require_deposit(folder)
                        destination=s.safe((s.rel(folder)+'/'+filename).lstrip('/'),True)
                        if destination.exists():raise AppError(409,'Un document porte déjà ce nom')
                        # O_EXCL interdit d'écraser un document existant, y compris sur SMB.
                        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o660)
                        try:
                            with os.fdopen(fd,'wb') as output, source.open('rb') as document:
                                shutil.copyfileobj(document,output,1024*1024)
                        except Exception:
                            destination.unlink(missing_ok=True)
                            raise
                    self.app.log.info('Document numérisé par %s : %s',self.current_user(),destination.name)
                s.index()
                return self.json({'item':s.info(destination,s.root)},201)
            finally:
                self.app.scan_lock.release()
        if path=='/api/upload':
            folder=self.qs('folder');name=self.qs('name')
            s.validate_name(name)
            parent=s.safe(folder)
            if not parent.is_dir():raise AppError(400,'Dossier de destination introuvable')
            dest=s.safe((s.rel(folder)+'/'+name).lstrip('/'),True)
            if dest.exists():raise AppError(409,'Un fichier porte déjà ce nom')
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:raise AppError(400,'Taille invalide')
            if size<0 or size>MAX_UPLOAD:raise AppError(413,'Fichier trop volumineux (250 Mo maximum)')
            temp=dest.parent/('.libreged-upload-'+secrets.token_hex(12))
            try:
                with temp.open('xb') as f:
                    left=size
                    while left:
                        block=self.rfile.read(min(left,1024*1024))
                        if not block:raise AppError(400,'Transfert interrompu')
                        f.write(block);left-=len(block)
                # Le verrou sérialise la validation finale et les changements
                # de restrictions ; utile si un administrateur révoque l'accès
                # pendant un transfert long.
                with s.lock:
                    self.require_deposit(folder)
                    # os.link refuse de remplacer un fichier créé entre-temps.
                    try:
                        os.link(temp,dest)
                    except OSError as exc:
                        if exc.errno not in (errno.EPERM,errno.ENOTSUP,errno.EOPNOTSUPP,errno.ENOSYS):raise
                        # Certains partages SMB/NAS n'acceptent pas les liens matériels.
                        fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644)
                        try:
                            with os.fdopen(fd,'wb') as out, temp.open('rb') as inp:
                                shutil.copyfileobj(inp,out,1024*1024)
                        except Exception:
                            dest.unlink(missing_ok=True)
                            raise
                self.app.log.info('Fichier importé : %s (%s octets)',dest.relative_to(s.root),size)
            finally:temp.unlink(missing_ok=True)
            if self.current_user()!='admin' or self.qs('defer_index')!='1':s.index()
            return self.json({'item':s.info(dest,s.root)},201)
        self.require_admin()
        data=self.parse_json()
        if path=='/api/native/restore':return self._native_restore(data)
        if path=='/api/mkdir':return self.json({'item':s.mkdir(data.get('parent',''),data.get('name',''))},201)
        if path=='/api/folder-color':return self.json({'item':s.set_folder_color(data.get('path',''),data.get('color',''))})
        if path=='/api/move':
            old=s.rel(data.get('source',''));new=s.rel(data.get('destination',''))
            with s.lock:
                item=s.move(old,new)
                self.app.access.move_path(old,new)
                self._move_native_versions(old,new)
            s.index();return self.json({'item':item})
        if path=='/api/delete':
            rel=s.rel(data.get('path',''))
            with s.lock:
                ident=s.delete(rel)
                self.app.access.store_deleted_path(ident,rel)
            return self.json({'ok':True,'trash_id':ident})
        if path=='/api/restore':
            ident=data.get('id','')
            with s.lock:
                self.app.access.restore_deleted_path(ident)
                try:item=s.restore(ident)
                except Exception:
                    self.app.access.cancel_restoration(ident)
                    raise
                self.app.access.finish_restoration(ident)
            return self.json({'item':item})
        if path=='/api/meta':return self.json({'meta':s.set_metadata(data.get('path',''),data.get('meta',{}))})
        if path=='/api/reindex':return self.json({'started':s.index(),'job':s.job})
        if path=='/api/metadata-import':
            if data.get('format')!='LibreGED-Web-meta-v1' or not isinstance(data.get('metadata'),list):raise AppError(400,'Format de sauvegarde incompatible')
            rows=data['metadata']
            if len(rows)>50000:raise AppError(413,'Sauvegarde trop volumineuse')
            count=0
            for row in rows:
                if not isinstance(row,dict):continue
                try:
                    p=s.safe(row.get('path',''))
                    if p.is_file() or p.is_dir():s.set_metadata(row['path'],row);count+=1
                except (ValueError,OSError):continue
            self.app.log.info('Métadonnées restaurées : %s',count)
            return self.json({'count':count})
        raise AppError(404,'Opération inconnue')

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True
    def __init__(self,address,app):
        super().__init__(address,Handler);self.app=app;self.maintenance=WriteBarrier();self.stopping=threading.Event();self.transition_lock=threading.Lock()

    def handle_error(self,request,client_address):
        # Avec HTTP/1.1, un navigateur peut fermer une connexion persistante
        # au moment où BaseHTTPRequestHandler attend une nouvelle requête.
        # socketserver imprime alors une traceback, même si le serveur fonctionne.
        exc=sys.exc_info()[1]
        if isinstance(exc,(ConnectionResetError,BrokenPipeError,ConnectionAbortedError,ssl.SSLEOFError)):
            self.app.log.debug('Connexion fermée par le client %s',client_address)
            return
        # Les véritables exceptions serveur restent visibles dans les logs.
        self.app.log.exception('Erreur HTTP inattendue (client %s)',client_address)

def main(argv=None, *, service_stop_event=None):
    parser=argparse.ArgumentParser(description='LibreGED NG – GED portable autonome')
    parser.add_argument('--root',help='Répertoire des documents')
    parser.add_argument('--data',help='Répertoire base, journaux et cache')
    parser.add_argument('--installed',action='store_true',help='Utiliser un profil utilisateur persistant (mode installé)')
    parser.add_argument('--port',type=int,help='Port HTTP (par défaut 8765, 0 = automatique en local)')
    parser.add_argument('--network',action='store_true',help='Autoriser les clients du réseau (authentification obligatoire)')
    parser.add_argument('--desktop-ui',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--desktop-pipe',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--server-mount',help='Point de montage NAS requis au démarrage du service (Linux)')
    parser.add_argument('--server-service',action='store_true',help='Démarrer un profil HTTPS existant sans interface ni saisie')
    parser.add_argument('--no-browser',action='store_true',help='Ne pas ouvrir le navigateur')
    parser.add_argument('--https-cert',help='Certificat TLS (PEM) en mode réseau')
    parser.add_argument('--https-key',help='Clé privée TLS (PEM) en mode réseau')
    parser.add_argument('--allow-insecure-lan',action='store_true',help='Accepter HTTP non chiffré sur un LAN de confiance (déconseillé)')
    parser.add_argument('--hostname',help='Nom DNS ou IPv4 privée autorisé en mode réseau historique')
    parser.add_argument('--reset-admin-password',action='store_true',help='Réinitialiser hors ligne le mot de passe administrateur du profil réseau installé')
    args=parser.parse_args(argv)
    if service_stop_event is not None and not args.server_service:
        parser.error("Service stop event requires --server-service")
    if args.server_mount and not args.server_service:
        parser.error('--server-mount requires --server-service')
    if args.server_service:
        if not args.installed or not args.data or any((args.root,args.network,args.https_cert,args.https_key,args.allow_insecure_lan,args.hostname,args.port is not None,args.reset_admin_password,args.desktop_ui,args.desktop_pipe)):
            parser.error('--server-service requires --installed --data and an existing HTTPS profile; no overrides')
        args.no_browser=True
    stop_event=service_stop_event
    if args.desktop_pipe:
        if not args.desktop_ui or sys.stdin is None:
            parser.error('--desktop-pipe requires a desktop controller with an inherited input pipe')
        from desktop_stop import watch_parent
        stop_event=watch_parent(sys.stdin)
    if args.port is not None and not 0<=args.port<=65535:parser.error('Port invalide')
    if bool(args.https_cert)!=bool(args.https_key):parser.error('Fournir à la fois --https-cert et --https-key')
    data=Path(args.data or (installed_data() if args.installed else BASE/'data')).expanduser().resolve()
    setup_status=None
    try:
        with ExitStack() as locks:
            anchor=data
            locks.enter_context(ProfileLock(anchor))
            if args.installed:
                data=active_data(anchor)
                if data!=anchor:
                    if args.root:raise ValueError('Profil actif basculé : ne pas préciser --root / Switched profile: omit --root')
                    locks.enter_context(ProfileLock(data))
            profile=load_profile(data) if args.installed else None
            if args.server_service:
                from server_service import require_network, require_mount
                service_root, _ = require_network(data,WEB)
                if args.server_mount:
                    require_mount(service_root,args.server_mount)
            if args.reset_admin_password:
                if not args.installed or not profile or profile.get('setup',{}).get('mode')!='network':
                    raise ValueError('Récupération réservée à un profil réseau installé existant')
                new=getpass.getpass('Nouveau mot de passe administrateur : ')
                if new!=getpass.getpass('Confirmation : '):raise ValueError('Les mots de passe diffèrent')
                profile['setup']['admin']=AdminCredential.create(new)
                write_profile(data,profile)
                print('Mot de passe administrateur réinitialisé. Redémarrez LibreGED.')
                return
            if args.hostname:
                if not args.network or (profile and profile.get('setup')):raise ValueError('--hostname réservé au mode réseau historique')
                args.hostname=valid_hostname(args.hostname)
            # Un profil géré ne doit pas être ouvert par erreur avec le lanceur historique.
            if not args.installed and (data/'profile.json').exists():
                existing=load_profile(data)
                if existing and existing.get('setup') is not None:
                    raise ValueError('Profil configuré : utiliser DEMARRAGE_LOCAL ou --installed')
            settings=profile.get('setup') if profile else None
            # Un profil existant ou une configuration explicite ne déclenche jamais l’assistant.
            if args.installed and profile is None and not args.root and (data/'ged.sqlite3').exists():
                raise ValueError('Base existante sans profil : préciser --root après sauvegarde')
            if (args.installed and profile is None and not args.root and not args.no_browser
                    and not args.network and not args.https_cert and not args.allow_insecure_lan):
                setup=run_setup(data,WEB,args.port if args.port is not None else 8765, open_ui=not args.desktop_ui, stop_event=stop_event)
                if setup is None:return
                (root,settings),setup_status=setup
            else:
                root=installed_root(data,args.root) if args.installed else Path(args.root or BASE/'Documents').expanduser().resolve()
            password=None
            if settings is not None:
                # Éviter qu’un profil réseau configuré ne soit démarré sans authentification/TLS.
                if args.allow_insecure_lan or args.https_cert or args.https_key or (args.network and settings['mode']=='local'):
                    raise ValueError('Les options réseau explicites sont incompatibles avec ce profil configuré. Utiliser un profil distinct.')
                args.network=settings['mode']=='network'
                if args.network:
                    args.https_cert=settings['https_cert'];args.https_key=settings['https_key']
                    password=AdminCredential(settings['admin'])
                    if args.port is None or (profile is None and args.port==0):args.port=settings['port']
                    # Une clé privée n’est jamais autorisée dans les documents indexés.
                    for p in (args.https_cert,args.https_key):
                        if Path(p).resolve().is_relative_to(root):raise ValueError('Certificat ou clé privée dans la bibliothèque')
            from portable_mode import base_for_data
            if base_for_data(anchor) is not None and args.network:
                raise ValueError('Mode portable réservé à un usage local / Portable edition is local only')
            if args.port is None:args.port=8765
            if args.network and args.port==0 and settings is not None:raise ValueError('Port fixe requis pour ce profil réseau')
            if args.network and not args.https_cert and not args.allow_insecure_lan:
                parser.error('Mode réseau sécurisé : fournir --https-cert et --https-key (ou --allow-insecure-lan pour un LAN privé de confiance)')
            if args.network and password is None:
                password=os.environ.get('LIBREGED_PASSWORD') or getpass.getpass('Mot de passe LibreGED (réseau) : ')
                password=AdminCredential(AdminCredential.create(password))
                if not args.https_cert:print('ATTENTION : HTTP en clair. Ne pas utiliser sur un réseau non fiable.')
            if stop_event is not None and stop_event.is_set():return
            run_server(args,root,data,password,settings,setup_status,anchor,locks,stop_event=stop_event)
    except (OSError,ValueError,RuntimeError) as exc:
        if setup_status:
            setup_status.report_startup('failed')
            # Laisser le navigateur lire le résultat avant la fin du processus.
            time.sleep(5)
        parser.exit(1,f'LibreGED : {exc}\n')
    finally:
        if setup_status:
            setup_status.close_setup()


def run_server(args,root,data,password,settings=None,setup_status=None,anchor=None,locks=None,*,stop_event=None):
    # Charger le TLS avant d’initialiser une nouvelle base ou d’ouvrir un port.
    context=tls_context(args.https_cert,args.https_key) if args.https_cert else None
    for p in (args.https_cert,args.https_key):
        if p and Path(p).resolve().is_relative_to(Path(root).resolve()):raise ValueError('Certificat ou clé privée dans la bibliothèque')
    guard=None
    if getattr(args,'server_mount',None):
        from server_service import MountGuard
        guard=MountGuard(root,args.server_mount)
    host='0.0.0.0' if args.network else '127.0.0.1'
    try:server=Server((host,args.port),None)
    except OSError:
        if args.port==0 or args.network:raise
        print(f'Port {args.port} occupé, choix d’un port libre…')
        server=Server((host,0),None)
    try:
        # Le port a été réservé : une erreur de liaison ne crée pas de base orpheline.
        app=Application(root,data,password,isolated_log=True)
        app.store.storage_guard=guard
        app.store.check_storage()
        server.app=app
        app.native_local_launch=bool(args.installed and not args.network and not args.no_browser and (frozen() or (BASE/'companion'/'companion.py').is_file()) and importlib.util.find_spec('tkinter') is not None and importlib.util.find_spec('_tkinter') is not None)
        if settings and settings['mode']=='network':
            app.allowed_host=settings['hostname']
            app.managed_admin=True
        elif getattr(args,'hostname',None):app.allowed_host=args.hostname
        if context:
            server.socket=context.wrap_socket(server.socket,server_side=True)
            app.secure=True
        if args.installed:save_profile(data,app.store.root,settings)
        if guard is None and args.installed and not args.root and (not args.network or app.managed_admin) and anchor is not None and locks is not None:
            def factory(newroot,newdata,old,settings):
                candidate=Application(newroot,newdata,AdminCredential(settings['admin']) if old.network else None,isolated_log=True)
                candidate.network=old.network;candidate.secure=old.secure;candidate.allowed_host=old.allowed_host
                candidate.managed_admin=old.managed_admin;candidate.native_local_launch=old.native_local_launch
                return candidate
            app.activation=Activation(anchor,server,locks,factory)
            app.activation_transport={k:v for k,v in (settings or {'mode':'local'}).items() if k!='admin'}
    except BaseException:
        server.server_close();raise
    port=server.server_address[1]
    scheme='https' if app.secure else 'http'
    address=app.allowed_host or '127.0.0.1'
    url=f'{scheme}://{address}:{port}/'
    print(f'LibreGED NG | {url} | Documents : {app.store.root}', flush=True)
    print(f'Logs : {app.data/"libreged.log"}')
    if args.network:print(f'Clients LAN : {url if app.allowed_host else f"{scheme}://ADRESSE_IP_DE_CE_PC:{port}/"}')
    app.log.info('Serveur démarré, port %s, réseau=%s, documents=%s',port,args.network,app.store.root)
    app.store.index()
    if setup_status:
        setup_status.report_startup('ready',url)
    if not args.no_browser and not getattr(args,'desktop_ui',False):
        threading.Timer(0.7,lambda:open_browser(url)).start()
    def stop(signum, frame):
        raise KeyboardInterrupt
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM,stop)
    app.backups.launch()
    if getattr(args,'desktop_ui',False):
        print('Desktop interface ready : '+url, flush=True)
    if stop_event is not None:
        def stop_from_parent():
            stop_event.wait()
            server.stopping.set()
            server.shutdown()
        threading.Thread(target=stop_from_parent, name='DesktopStop', daemon=True).start()
    try:server.serve_forever(poll_interval=.25)
    except KeyboardInterrupt:pass
    finally:
        server.stopping.set();server.shutdown();server.server_close()
        # Wait for a transition already in progress, then stop the selected
        # generation. A worker that has not entered the transition will see
        # the stopping event and abort before committing.
        with server.transition_lock:stopping_app=server.app
        stopping_app.backups.close()
        stopping_app.log.info('Serveur arrêté');stopping_app.close_logs()

if __name__=='__main__':main()
