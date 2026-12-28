#!/usr/bin/env python3
"""Offline backup and restore. No overwrite of an existing library."""
import argparse
from contextlib import closing, nullcontext
import errno
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from runtime_profile import ProfileLock, load_profile, write_profile
from backup_crypto import encrypt_file, is_encrypted, plain_archive, password_bytes, valid_verifier, available


def disjoint(a,b):
    if a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError('Les emplacements doivent être distincts et non imbriqués')


def digest(stream):
    h=hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def inventory(folder,prefix):
    if not folder.exists(): return
    if folder.is_symlink() or not folder.is_dir(): raise ValueError('Dossier invalide : '+str(folder))
    yield folder,prefix+'/'
    for current,dirs,files in os.walk(folder,followlinks=False,onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in sorted(dirs+files):
            p=Path(current)/name
            if p.is_symlink() or not (p.is_dir() or p.is_file()): raise ValueError('Lien ou fichier spécial non sauvegardé : '+str(p))
            yield p,prefix+'/'+p.relative_to(folder).as_posix()+('/' if p.is_dir() else '')


def safe_name(name):
    p=PurePosixPath(name)
    if not name or any(c in name for c in '\\:<>"|?*') or any(ord(c)<32 for c in name) or '//' in name or p.is_absolute() or any(x in ('','.','..') for x in name.rstrip('/').split('/')):
        raise ValueError('Chemin interdit : '+name)
    if any(x.endswith(('.', ' ')) or x.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in p.parts):
        raise ValueError('Nom non portable : '+name)
    if not (name=='Documents/' or name.startswith('Documents/') or name in ('data/ged.sqlite3','data/profile.json','data/backup-settings.json','data/trash/','data/native-versions/') or name.startswith(('data/trash/','data/native-versions/'))):
        raise ValueError('Entrée non autorisée : '+name)
    return p


def collision_key(name):
    return unicodedata.normalize('NFC', name.rstrip('/')).casefold()


def file_signature(p):
    st=p.lstat()
    return (st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino)


def verify_db(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('Base SQLite endommagée')
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='files'").fetchone(): raise ValueError('Base LibreGED invalide')


def publish(tmp,out):
    # Publish without overwriting existing files, including on NAS without hard links.
    # Windows _commit requires a writable descriptor, even for an unchanged archive.
    with open(tmp,'r+b') as stream: os.fsync(stream.fileno())
    try:
        os.link(tmp,out)
    except OSError as exc:
        if exc.errno not in (errno.EPERM,errno.EACCES,errno.EXDEV,errno.ENOSYS,errno.EOPNOTSUPP,errno.EMLINK): raise
        with open(tmp,'rb') as src, os.fdopen(os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as dest:
            try: shutil.copyfileobj(src,dest);dest.flush();os.fsync(dest.fileno())
            except BaseException: dest.close();out.unlink(missing_ok=True);raise
    try: os.chmod(out,0o600)
    except OSError: pass


def backup(root,data,out,*,_live=False,progress=None,password=None,storage_check=None):
    if storage_check: storage_check()
    if password is None:
        if Path(out).suffix.lower()=='.lgbak': raise ValueError('Extension réservée aux sauvegardes chiffrées / Extension reserved for encrypted backups')
        return _backup_zip(root,data,out,_live=_live,progress=progress,storage_check=storage_check)
    password_bytes(password,new=True)
    if not available(): raise RuntimeError('Chiffrement indisponible : installez Python cryptography / Encryption unavailable: install Python cryptography')
    root,data,out=(Path(p).expanduser().resolve() for p in (root,data,out))
    if out.suffix.lower()!='.lgbak': raise ValueError('Utilisez l’extension .lgbak / Use the .lgbak extension')
    disjoint(root,data)
    if out.is_relative_to(root) or out.is_relative_to(data): raise ValueError('Sauvegarde hors documents et données obligatoire')
    if out.exists(): raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    # Plaintext staging is local, in a private temporary directory, never in the backup destination.
    with tempfile.TemporaryDirectory(prefix='libreged-plain-') as work:
        if Path(work).resolve().is_relative_to(out.parent): raise ValueError('Le volume temporaire doit être distinct du dossier de sauvegarde / Temporary directory must be outside the backup destination')
        plain=Path(work)/'archive.zip'
        _backup_zip(root,data,plain,_live=_live,progress=(lambda stage,done,total: progress("copy_check" if stage=="verify" else stage,done,total)) if progress else None,storage_check=storage_check)
        with tempfile.TemporaryDirectory(prefix='.libreged-encrypted-',dir=out.parent) as stage:
            encrypted=Path(stage)/'archive.lgbak'
            if progress: progress('encrypt',0,1)
            encrypt_file(plain,encrypted,password)
            plain.unlink()
            if progress: progress('verify',0,1)
            verify(encrypted,password=password)
            if storage_check: storage_check()
            publish(encrypted,out)
    return out


def _backup_zip(root,data,out,*,_live=False,progress=None,storage_check=None):
    root,data,out=(Path(p).expanduser().resolve() for p in (root,data,out))
    disjoint(root,data)
    if out.is_relative_to(root) or out.is_relative_to(data): raise ValueError('Sauvegarde hors documents et données obligatoire')
    if not root.is_dir() or not (data/'ged.sqlite3').is_file(): raise ValueError('Bibliothèque ou base introuvable')
    for name in ('ged.sqlite3','ged.sqlite3-wal','profile.json','backup-settings.json'):
        if (data/name).is_symlink(): raise ValueError('Lien interdit dans le profil : '+name)
    if out.exists(): raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    with (nullcontext() if _live else ProfileLock(data)), tempfile.TemporaryDirectory() as work, closing(sqlite3.connect((data/'ged.sqlite3').as_uri()+'?mode=ro',uri=True)) as src:
        profile=load_profile(data)
        if profile and Path(profile['root']).resolve()!=root: raise ValueError('Bibliothèque différente du profil')
        def sources():
            entries=[]
            if profile: entries.append((data/'profile.json','data/profile.json'))
            if (data/'backup-settings.json').is_file(): entries.append((data/'backup-settings.json','data/backup-settings.json'))
            for folder,prefix in [(root,'Documents'),(data/'trash','data/trash'),(data/'native-versions','data/native-versions')]: entries.extend(inventory(folder,prefix))
            return entries
        originals=sources()
        signatures={name:file_signature(p) for p,name in originals}
        db_before=file_signature(data/'ged.sqlite3')
        data_version=src.execute('PRAGMA data_version').fetchone()[0]
        snap=Path(work)/'ged.sqlite3'
        with closing(sqlite3.connect(snap)) as dst: src.backup(dst)
        verify_db(snap)
        entries=[(snap,'data/ged.sqlite3')]+originals
        fd,tmp=tempfile.mkstemp(prefix='.libreged-',suffix='.tmp',dir=out.parent);os.close(fd)
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,allowZip64=True,strict_timestamps=False) as z:
                hashes={};times={};seen=set()
                for index,(p,name) in enumerate(entries):
                    if storage_check: storage_check()
                    if progress: progress("copy",index,len(entries))
                    safe_name(name)
                    key=collision_key(name)
                    if key in seen: raise ValueError('Collision de noms : '+name)
                    seen.add(key)
                    if p.is_symlink(): raise ValueError('Lien interdit : '+str(p))
                    before=p.stat()
                    times[name]=before.st_mtime_ns
                    # ZIP names are POSIX, even when ZipInfo.from_file normalizes
                    # the filesystem path using Windows separators. Keep both
                    # names identical for read-after-write verification.
                    info=zipfile.ZipInfo.from_file(p,name,strict_timestamps=False)
                    info.filename=info.orig_filename=name
                    if name.endswith('/'):
                        z.writestr(info,b'')
                    else:
                        info.compress_type=z.compression
                        with p.open('rb') as src_file,z.open(info,'w') as dst_file:
                            shutil.copyfileobj(src_file,dst_file,1024*1024)
                    if not name.endswith('/'):
                        with z.open(name) as f: hashes[name]=digest(f)
                        after=p.stat()
                        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns): raise ValueError('Fichier modifié pendant la sauvegarde : '+str(p))
                    else: hashes[name]=None
                if file_signature(data/'ged.sqlite3')!=db_before or src.execute('PRAGMA data_version').fetchone()[0]!=data_version or {name:file_signature(p) for p,name in sources()}!=signatures: raise ValueError('La bibliothèque a changé pendant la sauvegarde ; recommencez application arrêtée')
                z.writestr('manifest.json',json.dumps({'format':1,'entries':hashes,'mtime_ns':times,'created_at':datetime.now().astimezone().isoformat()},ensure_ascii=False))
            if progress: progress("verify",len(entries),len(entries))
            verify(tmp)
            if storage_check: storage_check()
            publish(tmp,out)
        finally: Path(tmp).unlink(missing_ok=True)
    return out


def checked(z):
    infos=z.infolist(); names=[i.filename for i in infos]
    if len(names)!=len(set(names)) or names.count('manifest.json')!=1: raise ValueError('Archive ambiguë ou ancienne (manifest absent)')
    manifest=z.getinfo('manifest.json')
    if manifest.file_size>64*1024*1024: raise ValueError('Manifest trop volumineux')
    m=json.loads(z.read(manifest))
    if not isinstance(m,dict) or m.get('format')!=1 or not isinstance(m.get('entries'),dict): raise ValueError('Format inconnu')
    entries=m['entries']
    if set(entries)!=set(names)-{'manifest.json'} or not {'Documents/','data/ged.sqlite3'}<=set(entries): raise ValueError('Archive incomplète')
    times=m.get('mtime_ns')
    if not isinstance(times,dict) or set(times)!=set(entries) or any(type(v)!=int or not -(2**63)<=v<2**63 for v in times.values()): raise ValueError('Horodatages invalides')
    seen=set()
    for i in infos:
        if i.filename=='manifest.json': continue
        safe_name(i.filename);key=collision_key(i.filename)
        if key in seen: raise ValueError('Collision de noms')
        seen.add(key)
        kind=stat.S_IFMT(i.external_attr>>16)
        if kind not in (0,stat.S_IFREG,stat.S_IFDIR): raise ValueError('Fichier spécial interdit')
        if i.is_dir():
            if entries[i.filename] is not None or i.file_size: raise ValueError('Dossier invalide')
        else:
            with z.open(i) as f:
                if digest(f)!=entries[i.filename]: raise ValueError('Intégrité incorrecte : '+i.filename)
    for name in entries:
        for parent in PurePosixPath(name).parents:
            if str(parent) not in ('.','data') and str(parent)+'/' not in entries: raise ValueError('Dossier parent absent : '+name)
    if z.getinfo('data/ged.sqlite3').is_dir() or not z.getinfo('Documents/').is_dir(): raise ValueError('Archive incomplète')
    return infos,times,entries


def verify(archive,password=None):
    with plain_archive(archive,password) as plain, zipfile.ZipFile(plain) as z, tempfile.TemporaryDirectory() as work:
        infos,_,_=checked(z)
        snap=Path(work)/'ged.sqlite3'
        with z.open('data/ged.sqlite3') as src,snap.open('xb') as dst: shutil.copyfileobj(src,dst)
        verify_db(snap)
        return len(infos)-1


def restore(archive,root,data,network=None,*,password=None):
    root,data=(Path(p).expanduser().resolve() for p in (root,data));disjoint(root,data)
    if root.exists() or data.exists(): raise FileExistsError('Choisissez deux nouveaux dossiers inexistants')
    # Never extract into the live application or replace an existing profile.
    created=[]
    try:
        with plain_archive(archive,password) as plain, zipfile.ZipFile(plain) as z:
            infos,times,entries=checked(z)
            directories=[]
            for dest in (root,data): dest.mkdir(parents=True,mode=0o700,exist_ok=False);created.append(dest)
            for i in infos:
                if i.filename=='manifest.json': continue
                p=safe_name(i.filename);dest=(root if p.parts[0]=='Documents' else data).joinpath(*p.parts[1:])
                if i.is_dir():
                    dest.mkdir(parents=True,exist_ok=True);directories.append((dest,times[i.filename]))
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    h=hashlib.sha256()
                    with z.open(i) as src,os.fdopen(os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as dst:
                        for block in iter(lambda:src.read(1024*1024),b''):
                            h.update(block);dst.write(block)
                    if h.hexdigest()!=entries[i.filename]: raise ValueError('Archive modifiée pendant la restauration')
                    os.utime(dest,ns=(times[i.filename],times[i.filename]))
            for dest,mtime in reversed(directories): os.utime(dest,ns=(mtime,mtime))
            verify_db(data/'ged.sqlite3')
            restore_backup_settings(data)
            # Preserve network auth; certificate paths must be configured separately on destination.
            profile_path=data/'profile.json'
            if profile_path.exists():
                profile=json.loads(profile_path.read_text(encoding='utf-8'))
                if not isinstance(profile,dict) or profile.get('schema')!=1 or not isinstance(profile.get('root'),str): raise ValueError('Profil invalide')
                if network is not None:
                    from setup_profile import valid_hostname,tls_context
                    settings=profile.get('setup',{})
                    if settings.get('mode')!='network': raise ValueError('Reconfiguration TLS réservée aux profils réseau')
                    hostname,cert,key,port=network
                    cert,key=(Path(p).expanduser().resolve() for p in (cert,key))
                    for p in (cert,key):
                        if p.is_relative_to(root): raise ValueError('Certificat ou clé privée dans la bibliothèque')
                    tls_context(str(cert),str(key))
                    settings.update(hostname=valid_hostname(hostname),https_cert=str(cert),https_key=str(key),port=port)
                profile['root']=str(root);write_profile(data,profile)
                load_profile(data)
            else:
                if network is not None: raise ValueError('Aucun profil réseau à reconfigurer')
                write_profile(data,{'schema':1,'root':str(root)})
    except BaseException:
        for p in reversed(created): shutil.rmtree(p)
        raise


def restore_backup_settings(data):
    path=data/'backup-settings.json'
    if not path.exists(): return
    cfg=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(cfg,dict): raise ValueError('Réglages de sauvegarde invalides')
    history=cfg.get('history',[])
    if not isinstance(history,list): raise ValueError('Historique de sauvegarde invalide')
    rows=[]
    for r in history:
        if not isinstance(r,dict) or not all(isinstance(r.get(k),str) for k in ('path','name','date')) or type(r.get('size'))!=int or r['size']<0:
            raise ValueError('Historique de sauvegarde invalide')
        rows.append({**{k:r[k] for k in ('path','name','date','size')},'automatic':bool(r.get('automatic')),'verified':bool(r.get('verified')),'encrypted':bool(r.get('encrypted')),'restored':True})
    import re
    frequency=cfg.get('frequency','daily');hour=cfg.get('hour','22:00');retention=cfg.get('retention',7)
    if frequency not in ('daily','weekly','monthly') or not isinstance(hour,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',hour) or type(retention)!=int or not 0<=retention<=365: raise ValueError('Planification invalide')
    encrypted=bool(cfg.get('encrypted',False));verifier=cfg.get('password_verifier')
    if encrypted and not valid_verifier(verifier): raise ValueError('Vérificateur de sauvegarde invalide')
    from portable_mode import base_for_data, backup_config, encode, PREFIX
    base=base_for_data(data)
    # Historical portable paths in an archive must not be reinterpreted at a new destination.
    for row in rows:
        if row['path'].startswith(PREFIX): row['path']=''
    restored={'directory':str(base/'Sauvegardes' if base else data.parent/'LibreGED-Backups'/data.name),'enabled':False,'frequency':frequency,'hour':hour,'retention':retention,'last_slot':'','history':rows,'encrypted':encrypted,'password_verifier':verifier if encrypted else None}
    path.write_text(json.dumps(backup_config(data,restored,encode),ensure_ascii=False),encoding='utf-8')


def main():
    base=Path(__file__).resolve().parent
    p=argparse.ArgumentParser(description='LibreGED NG : sauvegarde hors ligne et restauration vers de nouveaux dossiers')
    p.add_argument('--root',default=str(base/'Documents'));p.add_argument('--data',default=str(base/'data'));p.add_argument('--out');p.add_argument('--verify');p.add_argument('--restore')
    p.add_argument('--hostname');p.add_argument('--https-cert');p.add_argument('--https-key');p.add_argument('--port',type=int)
    p.add_argument('--encrypt',action='store_true',help='Chiffrer une nouvelle sauvegarde / Encrypt a new backup')
    p.add_argument('--gui',action='store_true',help='Ouvrir l’assistant graphique hors ligne')
    a=p.parse_args()
    try:
        network=(a.hostname,a.https_cert,a.https_key,a.port)
        if any(v is not None for v in network) and (not a.restore or any(v is None for v in network)): p.error('Pour modifier le réseau à la restauration, fournir les quatre options TLS/nom/port')
        if a.encrypt and (a.verify or a.restore or a.gui): p.error('--encrypt : nouvelle sauvegarde en ligne de commande uniquement')
        from getpass import getpass
        password=None
        if a.encrypt:
            password=getpass('Mot de passe de sauvegarde / Backup password: ')
            password_bytes(password,new=True)
            if password!=getpass('Confirmez / Confirm: '): raise ValueError('Les mots de passe diffèrent / Passwords differ')
        elif (a.verify or a.restore) and is_encrypted(a.verify or a.restore):
            password=getpass('Mot de passe de sauvegarde / Backup password: ')
        if a.gui:
            from sauvegarde_gui import run
            run(a.data if a.data!=str(base/'data') else None)
        elif a.verify: print(f'Archive vérifiée : {verify(a.verify,password=password)} entrées')
        elif a.restore: restore(a.restore,a.root,a.data,network if a.hostname else None,password=password);print('Restauration terminée')
        else: print(backup(a.root,a.data,a.out or base/'Backups'/('LibreGED-'+datetime.now().strftime('%Y%m%d-%H%M%S')+('.lgbak' if a.encrypt else '.zip')),password=password))
    except (OSError,ValueError,RuntimeError,sqlite3.Error,zipfile.BadZipFile) as e: p.exit(1,f'LibreGED : {e}\n')

if __name__=='__main__': main()
