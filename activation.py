"""Atomic activation of a freshly restored library, without replacing files.

The launch profile remains the anchor; a separate pointer selects the active
profile. Only the installed launcher (without explicit root) enables switching.
"""
import json
import os
import tempfile
from pathlib import Path
from runtime_profile import ProfileLock, load_profile, write_profile
from contextlib import ExitStack
from sauvegarde import backup, verify, disjoint, verify_db
from datetime import datetime
import secrets

POINTER='active-library.json'


def read_pointer(anchor):
    anchor=Path(anchor).resolve();path=anchor/POINTER
    if path.is_symlink():raise ValueError('Lien de profil actif interdit / Active profile link forbidden')
    if not path.exists():return None
    obj=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(obj,dict) or obj.get('schema')!=1:raise ValueError('Profil actif invalide / Invalid active profile')
    from portable_mode import decode
    for key in ('data','previous','safety'):
        raw=decode(anchor,obj.get(key))
        obj[key]=raw
        if not isinstance(raw,str) or not Path(raw).is_absolute():raise ValueError('Chemin de profil actif invalide / Invalid active profile path')
    for key in ('data','previous'):
        raw=Path(obj[key]);target=raw.resolve()
        if raw.is_symlink() or raw!=target:raise ValueError('Lien de profil actif interdit / Active profile link forbidden')
        if target!=anchor:disjoint(anchor,target)
    if obj['data']==obj['previous']:raise ValueError('Profil actif invalide / Invalid active profile')
    return obj


def active_data(anchor):
    anchor=Path(anchor).resolve();obj=read_pointer(anchor)
    if obj is None:return anchor
    target=Path(obj['data'])
    if not target.is_dir() or not (target/'ged.sqlite3').is_file() or load_profile(target) is None:
        raise ValueError('Profil actif indisponible : utiliser Récupération / Active profile unavailable: use Recovery')
    return target


def commit_pointer(anchor,target,previous,safety,kind="restore"):
    """Publish the pointer only after candidate initialization succeeds."""
    anchor=Path(anchor).resolve();target=Path(target).resolve()
    if anchor!=target:disjoint(anchor,target)
    fd,name=tempfile.mkstemp(prefix='.active-library-',dir=anchor)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            from portable_mode import encode
            json.dump({'schema':1,'data':encode(anchor,str(target)),'previous':encode(anchor,str(previous)),'safety':encode(anchor,str(safety)),'kind':kind},f,ensure_ascii=False)
            f.flush();os.fsync(f.fileno())
        os.replace(name,anchor/POINTER)
        # The atomic replace is the commit point. A directory sync is best effort.
        try:
            d=os.open(anchor,os.O_RDONLY)
            try:os.fsync(d)
            finally:os.close(d)
        except OSError:pass
    finally:Path(name).unlink(missing_ok=True)


def backup_active(anchor,root,out,password=None):
    """Resolve the selector while holding the same launch-profile lock."""
    anchor=Path(anchor).expanduser().resolve()
    with ExitStack() as locks:
        locks.enter_context(ProfileLock(anchor))
        data=active_data(anchor)
        if data!=anchor:locks.enter_context(ProfileLock(data))
        return backup(root,data,out,_live=True,password=password)


def rollback_offline(anchor):
    """Change only the selector. The user must have stopped the engine."""
    anchor=Path(anchor).resolve()
    with ExitStack() as locks:
        locks.enter_context(ProfileLock(anchor))
        obj=read_pointer(anchor)
        if not obj:raise ValueError('Aucun basculement précédent / No previous switch')
        current,previous=(Path(obj[k]) for k in ('data','previous'))
        for p in (current,previous):
            if p!=anchor and p.is_dir():locks.enter_context(ProfileLock(p))
        profile=load_profile(previous)
        if not profile or not Path(profile['root']).is_dir():raise ValueError('Ancienne bibliothèque indisponible / Previous library unavailable')
        verify_db(previous/'ged.sqlite3')
        if profile.get('setup',{}).get('mode')=='network':
            from setup_profile import tls_context
            tls_context(profile['setup']['https_cert'],profile['setup']['https_key'])
        # Do not silently restore a different network mode or admin credential in
        # a running server; this operation is expressly offline.
        commit_pointer(anchor,previous,current,obj['safety'],kind='rollback')
        return previous


class Activation:
    def __init__(self,anchor,server,locks,factory):
        self.anchor=Path(anchor).resolve();self.server=server;self.locks=locks;self.factory=factory

    def details(self):
        return read_pointer(self.anchor)

    def __call__(self,destination):
        with self.server.transition_lock:
            return self.activate(destination)

    def activate(self,destination):
        old=self.server.app;service=old.backups
        destination=Path(destination).resolve();data=destination/'data';root=destination/'Documents'
        disjoint(self.anchor,destination)
        if self.server.stopping.is_set():raise RuntimeError('Arrêt du serveur / Server stopping')
        # Lock the freshly restored profile before validating or rewriting it.
        with ExitStack() as pending:
            pending.enter_context(ProfileLock(data))
            restored=load_profile(data)
            if not restored or Path(restored['root']).resolve()!=root or not root.is_dir():raise ValueError('Profil restauré invalide / Invalid restored profile')
            verify_db(data/'ged.sqlite3')
            # All existing requests drain, including reads and native downloads.
            # New requests get a temporary 503; no handler can cross the swap.
            with self.server.maintenance.snapshot(timeout=60):
                if service.stop_event.is_set() or self.server.stopping.is_set():raise RuntimeError('Arrêt du serveur / Server stopping')
                while True:
                    with old.store.lock:
                        if not old.store.job['running'] and not old.store._pending:break
                    if service.stop_event.wait(.2) or self.server.stopping.is_set():raise RuntimeError('Arrêt du serveur / Server stopping')
                # Keep current listener, HTTPS settings and administrator credential.
                # A restored archive cannot silently change the exposure of this server.
                current=load_profile(old.data)
                if current is None:raise ValueError('Profil installé requis / Installed profile required')
                settings=current.get('setup',{'mode':'local'})
                if (settings['mode']=='network')!=old.network:raise ValueError('Mode historique non pris en charge / Legacy mode not supported')
                if old.network:
                    from setup_profile import AdminCredential, tls_context
                    credential=AdminCredential(settings['admin'])
                    if settings['hostname']!=old.allowed_host or credential.salt!=old.password.salt or credential.digest!=old.password.digest:
                        raise ValueError('Configuration réseau modifiée : redémarrez avant le basculement / Network settings changed: restart before switching')
                    tls_context(settings['https_cert'],settings['https_key'])
                    runtime=getattr(old,'activation_transport',None)
                    if runtime is not None and runtime!={k:v for k,v in settings.items() if k!='admin'}:
                        raise ValueError('Configuration TLS modifiée : redémarrez avant le basculement / TLS settings changed: restart before switching')
                for k in ('https_cert','https_key'):
                    if settings.get(k) and Path(settings[k]).resolve().is_relative_to(root):raise ValueError('Certificat dans la bibliothèque / Certificate inside library')
                write_profile(data,{'schema':1,'root':str(root),'setup':settings})
                with service.lock:
                    secret=service._password if service.config['encrypted'] else None
                    if service.config['encrypted'] and secret is None:raise ValueError('Déverrouillez les sauvegardes chiffrées / Unlock encrypted backups')
                    outdir=service.directory(service.config['directory']);outdir.mkdir(parents=True,exist_ok=True,mode=0o700)
                disjoint(outdir,destination)
                safety=outdir/('LibreGED-Securite-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(8)+('.lgbak' if secret is not None else '.zip'))
                # The indexer's final queued pass may start just after its running
                # flag clears. Hold its lock while taking the actual snapshot.
                with old.store.lock:
                    if old.store.job['running']:raise RuntimeError('Indexation en cours : réessayez / Indexing in progress: try again')
                    backup(old.store.root,old.data,safety,_live=True,password=secret)
                verify(safety,password=secret)
                if service.stop_event.is_set() or self.server.stopping.is_set():raise RuntimeError('Arrêt du serveur / Server stopping')
                candidate=None;committed=False
                try:
                    candidate=self.factory(root,data,old,settings)
                    candidate.backups.recovery={'state':'success','message':'activated','destination':str(destination),'safety':str(safety)}
                    candidate.activation=self
                    candidate.activation_transport={k:v for k,v in settings.items() if k!='admin'}
                    # Restored settings disable automatic tasks. Starting the
                    # scheduler before commit is safe and makes launch failure reversible.
                    candidate.backups.launch()
                    if self.server.stopping.is_set():raise RuntimeError('Arrêt du serveur / Server stopping')
                    commit_pointer(self.anchor,data,old.data,safety)
                    committed=True
                    self.locks.callback(pending.pop_all().close)
                    self.server.app=candidate
                finally:
                    if not committed and candidate:
                        candidate.backups.close()
                        candidate.close_logs()
                # Old sessions, CSRF tokens, native tickets and scheduler are not reused.
                # Old documents and profile remain on disk. The safety archive is manual
                # and deliberately outside automatic rotation.
                try:
                    service.close()
                    with old.auth_lock:old.sessions.clear()
                    with old.native_lock:
                        old.native_tickets.clear();old.native_downloads.clear();old.native_writes.clear()
                    old.log.info('Bibliothèque désactivée / Library deactivated; sauvegarde : %s',safety)
                    old.close_logs()
                except Exception:candidate.log.exception('Nettoyage ancien profil / Previous profile cleanup')
                candidate.log.info('Bibliothèque activée / Library activated : %s',root)
                return str(safety)
