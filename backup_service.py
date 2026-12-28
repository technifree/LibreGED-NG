"""Server-owned backup jobs. Writes are suspended only while snapshot is taken."""
import json
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from sauvegarde import backup, verify, digest, restore, disjoint
from backup_crypto import available, make_verifier, check_password, valid_verifier


def slot(now, frequency, hour):
    h,m=map(int,hour.split(':'))
    today=now.replace(hour=h,minute=m,second=0,microsecond=0)
    if frequency=='weekly':
        today-=timedelta(days=today.weekday())
        if today>now: today-=timedelta(days=7)
    elif frequency=='monthly':
        today=today.replace(day=1)
        if today>now: today=(today-timedelta(days=1)).replace(day=1)
    elif today>now: today-=timedelta(days=1)
    return today.isoformat(timespec='minutes')


class WriteBarrier:
    """Allow normal concurrent requests; prevent new writes during backup."""
    def __init__(self):
        self.condition=threading.Condition();self.active=0;self.exclusive=False
    @contextmanager
    def request(self):
        with self.condition:
            allowed=not self.exclusive
            if allowed:self.active+=1
        try:yield allowed
        finally:
            if allowed:
                with self.condition:
                    self.active-=1;self.condition.notify_all()
    @contextmanager
    def snapshot(self,timeout=None):
        deadline=None if timeout is None else time.monotonic()+timeout
        def wait():
            remaining=None if deadline is None else deadline-time.monotonic()
            if remaining is not None and remaining<=0:raise RuntimeError('Accès en cours : réessayez / Active requests: try again')
            self.condition.wait(remaining)
        with self.condition:
            while self.exclusive:wait()
            self.exclusive=True
            try:
                while self.active:wait()
            except BaseException:
                self.exclusive=False;self.condition.notify_all();raise
        try:yield
        finally:
            with self.condition:
                self.exclusive=False;self.condition.notify_all()


class BackupService:
    def __init__(self, app):
        self.app=app; self.lock=threading.RLock(); self.stop_event=threading.Event()
        self.path=app.data/'backup-settings.json'; self.worker=None; self.scheduler=None
        self.config={'directory':str(app.data.parent/'LibreGED-Backups'/app.data.name),'enabled':False,'frequency':'daily','hour':'22:00','retention':7,'last_slot':'','history':[],'encrypted':False,'password_verifier':None}
        from portable_mode import base_for_data, backup_config, decode
        base=base_for_data(app.data)
        if base is not None: self.config['directory']=str(base/'Sauvegardes')
        if self.path.exists():
            saved=json.loads(self.path.read_text(encoding='utf-8')); self.config.update(backup_config(app.data,saved,decode))
        self._password=None
        self.recovery={'state':'idle','message':'','destination':''}
        self._staged_path=None;self._import_done=threading.Event();self._import_done.set()
        self.status={'state':'locked' if self.config['encrypted'] else 'idle','message':'','done':0,'total':0}
    def save(self):
        import tempfile
        fd,name=tempfile.mkstemp(prefix='.backup-settings-',dir=self.app.data)
        try:
            from portable_mode import backup_config, encode
            with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(backup_config(self.app.data,self.config,encode),f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(name,self.path)
        finally: Path(name).unlink(missing_ok=True)
    def directory(self,value):
        if not isinstance(value,str) or not value.strip(): raise ValueError('Dossier de sauvegarde requis')
        p=Path(value).expanduser()
        if not p.is_absolute(): raise ValueError('Chemin absolu du serveur requis')
        p=p.resolve()
        for other in (self.app.store.root,self.app.data):
            if p.is_relative_to(other) or other.is_relative_to(p): raise ValueError('Choisissez un dossier distinct des documents et des données')
        return p
    def configure(self,data):
        with self.lock:
            if self.status['state']=='running' or self.recovery['state']=='running': raise ValueError('Opération en cours / Operation in progress')
            directory=self.directory(data.get('directory'))
            enabled=data.get('enabled');freq=data.get('frequency');hour=data.get('hour');ret=data.get('retention')
            if type(enabled)!=bool or freq not in ('daily','weekly','monthly') or not isinstance(hour,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',hour) or type(ret)!=int or not 0<=ret<=365: raise ValueError('Planification invalide')
            encrypted=data.get('encrypted',self.config['encrypted'])
            password=data.get('password','');change=data.get('change_password',False)
            if type(encrypted)!=bool or not isinstance(password,str) or type(change)!=bool:raise ValueError('Protection invalide / Invalid protection settings')
            verifier=self.config['password_verifier'];new_password=self._password
            if encrypted:
                if not available():raise ValueError('Installez Python cryptography / Install Python cryptography')
                if change and not password:raise ValueError('Nouveau mot de passe requis / New password required')
                if not self.config['encrypted'] or change:
                    verifier=make_verifier(password);new_password=password
                elif not valid_verifier(verifier):raise ValueError('Vérificateur invalide / Invalid password verifier')
                elif password:
                    if not check_password(password,verifier):raise ValueError('Mot de passe de sauvegarde incorrect / Incorrect backup password')
                    new_password=password
            else:
                if password or change:raise ValueError('Activez le chiffrement avant de définir un mot de passe / Enable encryption before setting a password')
                verifier=None;new_password=None
            directory.mkdir(parents=True,exist_ok=True,mode=0o700)
            before=self.config.copy()
            changed=any(self.config[k]!=v for k,v in [('enabled',enabled),('frequency',freq),('hour',hour)])
            self.config.update(directory=str(directory),enabled=enabled,frequency=freq,hour=hour,retention=ret,encrypted=encrypted,password_verifier=verifier)
            if changed:self.config['last_slot']=slot(datetime.now(),freq,hour)
            try:self.save()
            except BaseException:self.config=before;raise
            self._password=new_password
            if encrypted and new_password is None:self.status.update(state='locked',message='')
            elif self.status['state']=='locked':self.status.update(state='idle',message='')
    def unlock(self,password,start=False):
        """Unlock the current protection without rewriting settings; optionally start atomically."""
        with self.lock:
            if self.stop_event.is_set() or self.status['state']=='running' or self.recovery['state']=='running':
                raise ValueError('Opération en cours / Operation in progress')
            if not isinstance(password,str) or not password or type(start)!=bool:
                raise ValueError('Mot de passe de sauvegarde requis / Backup password required')
            if not self.config['encrypted']:
                raise ValueError('Protection modifiée : vérifiez les paramètres / Protection changed: check settings')
            if not available() or not valid_verifier(self.config['password_verifier']):
                raise ValueError('Protection indisponible / Protection unavailable')
            if not check_password(password,self.config['password_verifier']):
                raise ValueError('Mot de passe de sauvegarde incorrect / Incorrect backup password')
            previous_password=self._password;previous_status=dict(self.status)
            self._password=password
            if self.status['state']=='locked':self.status.update(state='idle',message='')
            if start:
                try:self.start()
                except Exception:
                    self._password=previous_password;self.status=previous_status;raise
    def snapshot(self):
        with self.lock:return {'config':{k:v for k,v in self.config.items() if k not in ('history','password_verifier')},'unlocked':not self.config['encrypted'] or self._password is not None,'crypto_available':available(),'activation_available':getattr(self.app,'activation',None) is not None,'activation_info':self.app.activation.details() if getattr(self.app,'activation',None) else None,'history':list(reversed(self.config['history'][-100:])),'status':dict(self.status),'recovery':dict(self.recovery)}
    def start(self,automatic=False,due=None):
        with self.lock:
            if self.stop_event.is_set() or self.status['state']=='running' or self.recovery['state']=='running':raise ValueError('Sauvegarde déjà en cours ou arrêt du serveur')
            if self.config['encrypted'] and self._password is None:raise ValueError('Déverrouillez les sauvegardes chiffrées / Unlock encrypted backups')
            dest=self.directory(self.config['directory']);dest.mkdir(parents=True,exist_ok=True,mode=0o700)
            self.status={'state':'running','message':'waiting','done':0,'total':0}
            self.worker=threading.Thread(target=self.run,args=(dest,automatic,due,self._password if self.config['encrypted'] else None),name='Backup',daemon=False);self.worker.start()
    def import_archive(self, source, size, suffix):
        """Stream one external archive into private, temporary server storage."""
        with self.lock:
            if self.stop_event.is_set() or self.status['state']=='running' or self.recovery['state']=='running':
                raise ValueError('Opération en cours / Operation in progress')
            if suffix not in ('.zip','.lgbak') or size<=0:raise ValueError('Archive invalide / Invalid archive')
            self.recovery={'state':'running','message':'import','destination':''}
            self._import_done.clear()
        folder=None
        try:
            if shutil.disk_usage(self.app.data).free<size:raise OSError('Espace disque insuffisant / Insufficient disk space')
            folder=Path(tempfile.mkdtemp(prefix='.recovery-import-',dir=self.app.data))
            path=folder/('archive'+suffix)
            with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as out:
                left=size
                while left:
                    if self.stop_event.is_set():raise ValueError('Arrêt du serveur / Server stopping')
                    block=source.read(min(left,1024*1024))
                    if not block:raise ValueError('Transfert interrompu / Transfer interrupted')
                    out.write(block);left-=len(block)
            with self.lock:
                if self.stop_event.is_set():raise ValueError('Arrêt du serveur / Server stopping')
                old=self._staged_path
                self._staged_path=path
                self.recovery={'state':'idle','message':'imported','destination':''}
                if old:shutil.rmtree(old.parent,ignore_errors=True)
            return str(path)
        except BaseException:
            if folder:shutil.rmtree(folder,ignore_errors=True)
            with self.lock:self.recovery={'state':'error','message':'Import interrompu / Import failed','destination':''}
            raise
        finally:self._import_done.set()
    def recover(self, payload):
        """Verify or restore; optional activation never overwrites existing files."""
        with self.lock:
            if self.stop_event.is_set() or self.status['state']=='running' or self.recovery['state']=='running':
                raise ValueError('Opération en cours / Operation in progress')
            action=payload.get('action')
            if action not in ('verify','restore','activate'):raise ValueError('Action invalide / Invalid action')
            if action=='activate':
                if getattr(self.app,'activation',None) is None:raise ValueError('Activation réservée au profil installé / Activation requires installed profile')
                if self.config['encrypted'] and self._password is None:raise ValueError('Déverrouillez les sauvegardes chiffrées / Unlock encrypted backups')
            raw=payload.get('archive');password=payload.get('password','')
            if not isinstance(raw,str) or not raw.strip() or not isinstance(password,str) or len(password)>4096:
                raise ValueError('Archive ou mot de passe invalide / Invalid archive or password')
            archive=Path(raw).expanduser()
            if not archive.is_absolute() or archive.is_symlink() or archive.suffix.lower() not in ('.zip','.lgbak'):
                raise ValueError('Chemin absolu ZIP ou LGBAK requis / Absolute ZIP or LGBAK path required')
            archive=archive.resolve(strict=True)
            if not archive.is_file():raise ValueError('Archive invalide / Invalid archive')
            if archive!=self._staged_path:
                for other in (self.app.store.root,self.app.data):disjoint(archive,other.resolve())
            destination=None
            if action in ('restore','activate'):
                raw=payload.get('destination')
                if payload.get('auto_destination') is True and not raw:
                    anchor=getattr(self.app,'activation',None)
                    parent=(anchor.anchor if anchor else self.app.data).parent
                    raw=str(parent/('LibreGED-Restauration-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(4)))
                if not isinstance(raw,str) or not raw.strip():raise ValueError('Destination requise / Destination required')
                dest=Path(raw).expanduser()
                if not dest.is_absolute() or dest.is_symlink():raise ValueError('Chemin absolu requis / Absolute path required')
                destination=dest.resolve()
                for other in (self.app.store.root,self.app.data,self.directory(self.config['directory']),archive):disjoint(destination,other.resolve())
                if action=='activate':disjoint(destination,self.app.activation.anchor)
                if destination.exists():raise FileExistsError('Destination existante / Destination already exists')
                if not destination.parent.is_dir():raise ValueError('Le dossier parent doit exister / Parent directory must exist')
            self.recovery={'state':'running','message':action,'destination':''}
            self.worker=threading.Thread(target=self.run_recovery,args=(archive,destination,password or None,action=='activate'),name='Recovery',daemon=False)
            self.worker.start()
    def run_recovery(self,archive,destination,password,activate=False):
        created=False
        try:
            if destination is None:verify(archive,password=password)
            else:
                destination.mkdir(mode=0o700,exist_ok=False);created=True
                restore(archive,destination/'Documents',destination/'data',password=password)
                if activate:
                    with self.lock:self.recovery.update(message='maintenance',destination=str(destination))
                    self.app.activation(destination)
                    return
            with self.lock:self.recovery={'state':'success','message':'restored' if destination else 'verified','destination':str(destination or '')}
            self.app.log.info('Récupération vérifiée / Recovery verified')
        except Exception as exc:
            if created:
                try:destination.rmdir()
                except OSError:pass
            self.app.log.warning('Échec récupération / Recovery failed: %s',type(exc).__name__)
            with self.lock:self.recovery={'state':'error','message':str(exc),'destination':str(destination) if destination and (destination/'data'/'ged.sqlite3').is_file() else ''}
    def progress(self,stage,done,total):
        with self.lock:self.status.update(message=stage,done=done,total=total)
    def run(self,dest,automatic,due,password=None):
        out=dest/('LibreGED-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(8)+('.lgbak' if password is not None else '.zip'))
        try:
            # All HTTP writes share this gate. Indexer uses store.lock. Reads remain available.
            with self.app.backup_gate.snapshot():
                # Wait until an in-flight index has finished; it needs the store lock.
                while True:
                    with self.app.store.lock:
                        if not self.app.store.job["running"]:
                            backup(self.app.store.root,self.app.data,out,_live=True,progress=self.progress,password=password,storage_check=self.app.store.check_storage)
                            break
                    if self.stop_event.wait(.2):raise RuntimeError("Arrêt du serveur avant la sauvegarde")
            # Verify the actual published archive before updating history or rotating.
            verify(out,password=password)
            with out.open("rb") as f: archive_hash=digest(f)
            row={'path':str(out),'name':out.name,'date':datetime.now().isoformat(timespec='seconds'),'size':out.stat().st_size,'automatic':automatic,'verified':True,'sha256':archive_hash,'encrypted':password is not None}
            with self.lock:
                self.config['history'].append(row)
                if due:self.config['last_slot']=due
                self.save()
                if automatic:self.rotate(dest,password)
                self.status.update(state='success',message='complete')
            self.app.log.info('Sauvegarde vérifiée : %s',out)
        except Exception as exc:
            self.app.log.exception('Échec sauvegarde')
            with self.lock:self.status.update(state='error',message=str(exc))
    def rotate(self,dest,password=None):
        keep=self.config['retention']
        if not keep:return
        rows=[r for r in self.config['history'] if r['automatic'] and not r.get('restored') and bool(r.get('encrypted'))==(password is not None) and Path(r['path']).parent==dest]
        for row in rows[:-keep]:
            p=Path(row['path'])
            if p.name!=row['name'] or not re.fullmatch(r'LibreGED-\d{8}-\d{6}-[0-9a-f]{16}\.(?:zip|lgbak)',p.name) or p.is_symlink():continue
            # Never remove a file merely because its name matches. Check size and backup validity.
            try:
                if p.exists():
                    if p.stat().st_size!=row['size']:continue
                    with p.open('rb') as f:
                        if digest(f)!=row.get('sha256'):continue
                    verify(p,password=password);p.unlink()
                self.config['history'].remove(row)
            except Exception:self.app.log.warning('Rotation ignorée : %s',p)
        self.save()
    def tick(self,now=None):
        with self.lock:
            if not self.config['enabled'] or self.status['state']=='running' or self.recovery['state']=='running':return
            if self.config['encrypted'] and self._password is None:
                self.status.update(state='locked',message='');return
            due=slot(now or datetime.now(),self.config['frequency'],self.config['hour'])
            if due>self.config['last_slot']:
                # Record attempt, so failures do not retry every minute indefinitely.
                self.config['last_slot']=due;self.save()
                try:self.start(True,due)
                except Exception as exc:
                    self.status.update(state='error',message=str(exc));self.app.log.exception('Échec démarrage sauvegarde automatique')
    def loop(self):
        while not self.stop_event.wait(15):
            try:self.tick()
            except Exception:self.app.log.exception('Planification sauvegarde')
    def launch(self):
        self.scheduler=threading.Thread(target=self.loop,name='BackupSchedule',daemon=True);self.scheduler.start()
    def close(self):
        self.stop_event.set()
        if self.scheduler:self.scheduler.join()
        if self.worker and self.worker is not threading.current_thread():self.worker.join()
        self._import_done.wait(20)
        with self.lock:
            if self._staged_path:shutil.rmtree(self._staged_path.parent,ignore_errors=True);self._staged_path=None
        self._password=None
