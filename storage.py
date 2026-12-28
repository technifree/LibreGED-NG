"""Accès fichiers et base SQLite de LibreGED Web.
Tous les chemins de l'API sont relatifs à la bibliothèque autorisée.
"""
from pathlib import Path, PurePosixPath
from contextlib import contextmanager
import datetime as dt
import json
import os
import shutil
import re
import secrets
import sqlite3
import threading
from extraction import extract_text

class BadPath(ValueError):pass

class StorageUnavailable(RuntimeError):pass

def parent_of(path):
    return path.rsplit('/',1)[0] if '/' in path else ''

class Store:
    def __init__(self,root,data,log):
        self.root=Path(root).expanduser().resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.data=Path(data).resolve();self.data.mkdir(parents=True,exist_ok=True)
        self.db_path=self.data/'ged.sqlite3'
        self.lock=threading.RLock();self.log=log
        self.job={'running':False,'count':0,'done':0,'errors':0,'phase':'idle','message':'Index en attente'}
        self._pending=False
        self.storage_guard=None
        self._init()
    def rel(self,path):
        if not isinstance(path,str) or len(path)>4096 or '\\' in path or '\x00' in path:raise BadPath('Chemin incorrect')
        path=path.replace('//','/')
        p=PurePosixPath(path or '.')
        if p.is_absolute() or any(part in ('..','') for part in p.parts) or (p.parts and ':' in p.parts[0]):raise BadPath('Chemin non autorisé')
        return '' if str(p)=='.' else str(p)
    def check_storage(self):
        if self.storage_guard is not None:self.storage_guard()

    def safe(self,path,allow_missing=False):
        self.check_storage()
        rel=self.rel(path)
        curr=self.root
        for piece in PurePosixPath(rel).parts if rel else ():
            curr=curr/piece
            if curr.is_symlink():raise BadPath('Liens symboliques non autorisés')
        resolved=curr.resolve(strict=False)
        if not resolved.is_relative_to(self.root):raise BadPath('Accès en dehors de la bibliothèque refusé')
        if not allow_missing and not curr.exists():raise FileNotFoundError('Fichier ou dossier introuvable')
        return curr
    @contextmanager
    def _connect(self):
        c=sqlite3.connect(self.db_path,timeout=30)
        c.row_factory=sqlite3.Row
        try:
            with c:
                c.execute('PRAGMA busy_timeout=30000')
                yield c
        finally:
            c.close()
    def _init(self):
        with self._connect() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript('''
                CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, name TEXT NOT NULL, ext TEXT, size INTEGER, mtime_ns INTEGER, content TEXT);
                CREATE TABLE IF NOT EXISTS meta(path TEXT PRIMARY KEY, author TEXT DEFAULT '', tags TEXT DEFAULT '', comment TEXT DEFAULT '', version TEXT DEFAULT '', updated_at TEXT DEFAULT '');
                CREATE INDEX IF NOT EXISTS files_name_idx ON files(name);
                CREATE TABLE IF NOT EXISTS trash(id TEXT PRIMARY KEY, original_path TEXT NOT NULL, name TEXT NOT NULL, removed_at TEXT NOT NULL, is_dir INTEGER NOT NULL, meta_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS folder_colors(path TEXT PRIMARY KEY, color TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS trash_folder_colors(trash_id TEXT NOT NULL, path TEXT NOT NULL, color TEXT NOT NULL, PRIMARY KEY(trash_id,path));
            ''')
            try:
                c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(path UNINDEXED, name, content, tokenize="unicode61 remove_diacritics 2")')
                self.fts=True
            except sqlite3.OperationalError:
                self.fts=False;self.log.warning('SQLite FTS5 indisponible : recherche par LIKE')
    @staticmethod
    def info(path,root):
        st=path.stat()
        return {'name':path.name,'path':path.relative_to(root).as_posix(),'folder':path.is_dir(),'size':st.st_size if path.is_file() else 0,'modified':int(st.st_mtime),'ext':path.suffix.lower() if path.is_file() else ''}
    def listing(self,relative=''):
        base=self.safe(relative)
        if not base.is_dir():raise ValueError('Le chemin ne désigne pas un dossier')
        results=[]
        with os.scandir(base) as it:
            for d in it:
                try:
                    if d.is_symlink():continue
                    p=Path(d.path)
                    if d.is_dir(follow_symlinks=False) or d.is_file(follow_symlinks=False):results.append(self.info(p,self.root))
                except OSError as exc:self.log.warning('Accès impossible à %s : %s',d.path,exc)
        results.sort(key=lambda x:(not x['folder'],x['name'].casefold()))
        folders=[row['path'] for row in results if row['folder']]
        if folders:
            # Les couleurs sont chargées en une seule lecture SQL pour toute la liste.
            with self._connect() as c:
                shades=dict(c.execute('SELECT path,color FROM folder_colors WHERE path IN ('+','.join('?' for _ in folders)+')',folders)) if len(folders)<=900 else dict(c.execute('SELECT path,color FROM folder_colors'))
            for row in results:
                if row['folder']:row['color']=shades.get(row['path'],'default')
        return results
    FOLDER_COLORS=('default','blue','green','orange','purple','pink','gray')
    def set_folder_color(self,relative,color):
        folder=self.safe(relative)
        if folder==self.root or not folder.is_dir():raise ValueError('Sélectionnez un dossier de la bibliothèque')
        # Palette nommée historique ou code hexadécimal strict, jamais de CSS arbitraire.
        if not isinstance(color,str) or (color not in self.FOLDER_COLORS and not re.fullmatch(r'#[0-9a-fA-F]{6}',color)):
            raise ValueError('Couleur de dossier non autorisée')
        if color.startswith('#'):color=color.lower()
        rel=self.rel(relative)
        with self.lock,self._connect() as c:
            if color=='default':c.execute('DELETE FROM folder_colors WHERE path=?',(rel,))
            else:c.execute('INSERT INTO folder_colors(path,color) VALUES(?,?) ON CONFLICT(path) DO UPDATE SET color=excluded.color',(rel,color))
        self.log.info('Couleur dossier : %s -> %s',rel,color)
        return {'path':rel,'color':color}
    @staticmethod
    def _parse_tags(value):
        """Garde l'ordre, ignore les doublons sans tenir compte de la casse."""
        result=[];seen=set()
        for piece in (value or '').split(','):
            name=piece.strip();key=name.casefold()
            if name and key not in seen:
                seen.add(key);result.append(name)
        return result

    @classmethod
    def _merge_tags(cls,*groups):
        found=[];seen=set()
        for group in groups:
            for tag in group:
                key=tag.casefold()
                if key not in seen:
                    found.append(tag);seen.add(key)
        return found

    @staticmethod
    def _parent_paths(relative):
        """Racine et parents du fichier/dossier, sans le chemin de l'élément."""
        if not relative:return []
        parts=relative.split('/')
        return ['']+['/'.join(parts[:n]) for n in range(1,len(parts))]

    @classmethod
    def _inherited_from_map(cls,relative,tag_map):
        return cls._merge_tags(*(cls._parse_tags(tag_map.get(path,'')) for path in cls._parent_paths(relative)))

    def metadata(self,relative):
        path=self.safe(relative)
        rel=self.rel(relative)
        if not (path.is_file() or path.is_dir()):raise ValueError('Élément non pris en charge')
        with self._connect() as c:
            row=c.execute('SELECT author,tags,comment,version,updated_at FROM meta WHERE path=?',(rel,)).fetchone()
            parents=self._parent_paths(rel)
            found=c.execute('SELECT path,tags FROM meta WHERE path IN ('+','.join('?' for _ in parents)+')',parents).fetchall() if parents else []
        values=dict(row) if row else {'author':'','tags':'','comment':'','version':'','updated_at':''}
        inherited=self._inherited_from_map(rel,{r['path']:r['tags'] for r in found})
        own=self._parse_tags(values['tags'])
        values['folder']=path.is_dir()
        values['inherited_tags']=inherited
        values['effective_tags']=self._merge_tags(inherited,own)
        return values

    def set_metadata(self,relative,info):
        path=self.safe(relative)
        if not (path.is_file() or path.is_dir()):raise ValueError('Sélectionnez un fichier ou un dossier')
        rel=self.rel(relative)
        # Un dossier possède exclusivement des tags; les champs documentaires restent réservés aux fichiers.
        if path.is_dir():
            values={'author':'','tags':str(info.get('tags','')).strip()[:1000], 'comment':'','version':''}
        else:
            values={k:str(info.get(k,'')).strip()[:lim] for k,lim in [('author',150),('tags',1000),('comment',5000),('version',100)]}
        values['tags']=', '.join(self._parse_tags(values['tags']))
        values['updated_at']=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
        with self.lock,self._connect() as c:
            c.execute("""INSERT INTO meta(path,author,tags,comment,version,updated_at) VALUES(:path,:author,:tags,:comment,:version,:updated_at)
              ON CONFLICT(path) DO UPDATE SET author=excluded.author,tags=excluded.tags,comment=excluded.comment,version=excluded.version,updated_at=excluded.updated_at""",{'path':rel,**values})
        self.log.info('Métadonnées enregistrées : %s%s',rel,' (dossier)' if path.is_dir() else '')
        return self.metadata(rel)

    def tag_stats(self,allow_path=None):
        """Fréquence des tags effectifs par document, héritage inclus une seule fois."""
        with self._connect() as c:
            rows=c.execute("SELECT path,tags FROM meta WHERE tags!=''").fetchall()
            file_paths=[r['path'] for r in c.execute('SELECT path FROM files')]
        tag_map={r['path']:r['tags'] for r in rows}
        counts={};display={}
        for path in file_paths:
            if allow_path is not None and not allow_path(path):continue
            effective=self._merge_tags(self._inherited_from_map(path,tag_map),self._parse_tags(tag_map.get(path,'')))
            for tag in effective:
                key=tag.casefold();counts[key]=counts.get(key,0)+1;display.setdefault(key,tag)
        # Un dossier vide peut être taggé : le tag doit rester suggéré même sans document.
        for tag_path,value in tag_map.items():
            if allow_path is not None and not allow_path(tag_path):continue
            for tag in self._parse_tags(value):
                key=tag.casefold();counts.setdefault(key,0);display.setdefault(key,tag)
        stats=[{'tag':display[k],'count':counts[k]} for k in counts]
        stats.sort(key=lambda x:(-x['count'],x['tag'].casefold()))
        return stats

    def tags(self):
        return [item['tag'] for item in self.tag_stats()]
    def mkdir(self,parent,name):
        p=self.safe(parent)
        if not p.is_dir():raise ValueError('Dossier parent incorrect')
        self.validate_name(name)
        dest=self.safe((self.rel(parent)+'/'+name).lstrip('/'),True)
        dest.mkdir(exist_ok=False)
        self.log.info('Dossier créé : %s',dest.relative_to(self.root))
        return self.info(dest,self.root)
    @staticmethod
    def validate_name(name):
        if not isinstance(name,str) or not name or name.strip()!=name or name in ('.','..') or len(name)>220 or any(c in name for c in ('/','\\','\x00',':','<','>','|','?','*','"')):raise ValueError('Nom de fichier ou de dossier invalide')
    def move(self,relative,destination):
        src=self.safe(relative)
        if src==self.root:raise BadPath('Impossible de déplacer la racine')
        dst=self.safe(destination,True)
        if dst.exists():raise FileExistsError('Un élément porte déjà ce nom')
        if not dst.parent.is_dir():raise ValueError('Dossier destination introuvable')
        if src.is_dir() and dst.is_relative_to(src):raise BadPath('Déplacement circulaire refusé')
        self.validate_name(dst.name)
        src_rel=self.rel(relative);dst_rel=self.rel(destination)
        with self.lock:
            src.rename(dst)
            with self._connect() as c:
                for tbl in ('meta','files'):
                    rows=c.execute(f'SELECT path FROM {tbl} WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/')).fetchall()
                    for row in rows:
                        old=row['path'];new=dst_rel+old[len(src_rel):]
                        c.execute(f'UPDATE {tbl} SET path=? WHERE path=?',(new,old))
                if self.fts:
                    rows=c.execute('SELECT rowid,path FROM files_fts WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/')).fetchall()
                    for row in rows:c.execute('UPDATE files_fts SET path=? WHERE rowid=?',(dst_rel+row['path'][len(src_rel):],row['rowid']))
                rows=c.execute('SELECT path,color FROM folder_colors WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/')).fetchall()
                for row in rows:
                    c.execute('UPDATE folder_colors SET path=? WHERE path=?',(dst_rel+row['path'][len(src_rel):],row['path']))
        self.log.info('Déplacé/renommé : %s -> %s',src_rel,dst_rel)
        return self.info(dst,self.root)
    def delete(self,relative):
        target=self.safe(relative)
        if target==self.root:raise BadPath('Impossible de supprimer la racine')
        src_rel=self.rel(relative)
        trash_dir=self.data/'trash';trash_dir.mkdir(parents=True,exist_ok=True)
        ident=secrets.token_hex(12)
        bin_path=trash_dir/ident
        with self.lock:
            with self._connect() as c:
                rows=[dict(row) for row in c.execute('SELECT * FROM meta WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/'))]
            descriptor={'id':ident,'original_path':src_rel,'name':target.name,'removed_at':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'is_dir':int(target.is_dir()),'meta_json':json.dumps(rows,ensure_ascii=False)}
            # La corbeille est située dans le dossier de données, hors de la bibliothèque.
            # shutil.move prend en charge les volumes locaux et les partages montés.
            shutil.move(str(target),str(bin_path))
            with self._connect() as c:
                c.execute('INSERT INTO trash(id,original_path,name,removed_at,is_dir,meta_json) VALUES(:id,:original_path,:name,:removed_at,:is_dir,:meta_json)',descriptor)
                for tbl in ('meta','files','files_fts') if self.fts else ('meta','files'):
                    c.execute(f'DELETE FROM {tbl} WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/'))
                colors=c.execute('SELECT path,color FROM folder_colors WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/')).fetchall()
                for row in colors:c.execute('INSERT INTO trash_folder_colors(trash_id,path,color) VALUES(?,?,?)',(ident,row['path'],row['color']))
                c.execute('DELETE FROM folder_colors WHERE path=? OR substr(path,1,?)=?',(src_rel,len(src_rel)+1,src_rel+'/'))
        self.log.info('Mis en corbeille : %s (id %s)',src_rel,ident)
        return ident
    def trash_items(self):
        with self._connect() as c:
            return [{k:row[k] for k in ('id','original_path','name','removed_at','is_dir')} for row in c.execute('SELECT id,original_path,name,removed_at,is_dir FROM trash ORDER BY removed_at DESC LIMIT 300')]
    def restore(self,ident):
        if not isinstance(ident,str) or len(ident)!=24 or any(ch not in '0123456789abcdef' for ch in ident):raise BadPath('Identifiant de corbeille invalide')
        with self.lock,self._connect() as c:
            row=c.execute('SELECT * FROM trash WHERE id=?',(ident,)).fetchone()
            if row is None:raise FileNotFoundError('Élément introuvable dans la corbeille')
            target=self.safe(row['original_path'],True)
            if target.exists():raise FileExistsError('La destination existe déjà : renommez-la avant restauration')
            parent=self.safe(parent_of(row['original_path']),True)
            parent.mkdir(parents=True,exist_ok=True)
            src=self.data/'trash'/ident
            if not src.exists():raise FileNotFoundError('Contenu de corbeille indisponible')
            shutil.move(str(src),str(target))
            for meta in json.loads(row['meta_json']):
                c.execute('INSERT OR REPLACE INTO meta(path,author,tags,comment,version,updated_at) VALUES(?,?,?,?,?,?)',tuple(meta.get(k,'') for k in ('path','author','tags','comment','version','updated_at')))
            for saved in c.execute('SELECT path,color FROM trash_folder_colors WHERE trash_id=?',(ident,)).fetchall():
                c.execute('INSERT OR REPLACE INTO folder_colors(path,color) VALUES(?,?)',(saved['path'],saved['color']))
            c.execute('DELETE FROM trash_folder_colors WHERE trash_id=?',(ident,))
            c.execute('DELETE FROM trash WHERE id=?',(ident,))
        self.log.info('Restauré depuis la corbeille : %s',row['original_path'])
        self.index()
        return self.info(target,self.root)
    def index_file(self,relative):
        """Met à jour l'index d'un seul document sans relancer l'inventaire complet."""
        path=self.safe(relative)
        if not path.is_file():
            raise ValueError('Le chemin ne désigne pas un document')
        rel=self.rel(relative)
        stat=path.stat()
        try:
            text=extract_text(path,index=True)[:1_500_000]
        except Exception as exc:
            self.log.warning('Extraction impossible après modification native %s : %s',rel,exc)
            text=''
        with self.lock,self._connect() as c:
            self.check_storage()
            c.execute(
                'INSERT OR REPLACE INTO files(path,name,ext,size,mtime_ns,content) VALUES(?,?,?,?,?,?)',
                (rel,path.name,path.suffix.lower(),stat.st_size,stat.st_mtime_ns,text)
            )
            if self.fts:
                c.execute('DELETE FROM files_fts WHERE path=?',(rel,))
                c.execute('INSERT INTO files_fts(path,name,content) VALUES(?,?,?)',(rel,path.name,text))
        self.log.info('Document réindexé après modification : %s',rel)
        return {'path':rel,'size':stat.st_size,'modified':int(stat.st_mtime)}

    def index(self):
        self.check_storage()
        with self.lock:
            if self.job['running']:
                self._pending=True
                return False
            self.job={'running':True,'count':0,'done':0,'errors':0,'phase':'inventory','message':'Inventaire des documents…'}
        threading.Thread(target=self._scan,daemon=True,name='Indexation').start()
        return True
    def _walk_files(self):
        """Parcours séquentiel, liens symboliques non suivis."""
        def warn(exc):
            with self.lock:self.job['errors']+=1
            self.log.warning('Dossier non accessible pendant indexation : %s',exc)
        self.check_storage()
        for base,dirs,files in os.walk(self.root,followlinks=False,onerror=warn):
            self.check_storage()
            dirs[:]=[d for d in dirs if not (Path(base)/d).is_symlink()]
            for name in files:
                path=Path(base)/name
                if not path.is_symlink():yield path

    def _scan(self):
        try:
            on_disk=set()
            with self._connect() as c:
                existing={r['path']:(r['mtime_ns'],r['size']) for r in c.execute('SELECT path,mtime_ns,size FROM files')}
            # Premier parcours : compter sans charger toute la liste des fichiers en mémoire.
            count=sum(1 for _ in self._walk_files())
            with self.lock:
                self.job['count']=count
                self.job['phase']='processing'
                self.job['message']='Indexation des documents…'
            for path in self._walk_files():
                try:
                    rel=path.relative_to(self.root).as_posix()
                    self.check_storage()
                    stat=path.stat();on_disk.add(rel)
                    if existing.get(rel)==(stat.st_mtime_ns,stat.st_size):continue
                    try:text=extract_text(path,index=True)[:1_500_000]
                    except Exception as ex:
                        self.log.warning('Extraction impossible %s : %s',rel,ex);text=''
                    with self.lock,self._connect() as c:
                        self.check_storage()
                        c.execute('INSERT OR REPLACE INTO files(path,name,ext,size,mtime_ns,content) VALUES(?,?,?,?,?,?)',(rel,path.name,path.suffix.lower(),stat.st_size,stat.st_mtime_ns,text))
                        if self.fts:
                            c.execute('DELETE FROM files_fts WHERE path=?',(rel,))
                            c.execute('INSERT INTO files_fts(path,name,content) VALUES(?,?,?)',(rel,path.name,text))
                except (OSError,PermissionError,sqlite3.Error) as ex:
                    with self.lock:self.job['errors']+=1
                    self.log.warning('Indexation ignorée %s : %s',path,ex)
                finally:
                    with self.lock:self.job['done']+=1
            with self.lock:
                self.job['phase']='cleanup'
                self.job['message']='Mise à jour de la base…'
            with self.lock,self._connect() as c:
                self.check_storage()
                if self.job['errors']:
                    raise StorageUnavailable('Inventaire incomplet : anciennes entrées conservées / Incomplete scan: previous entries preserved')
                absent=set(existing)-on_disk
                for rel in absent:
                    c.execute('DELETE FROM files WHERE path=?',(rel,))
                    if self.fts:c.execute('DELETE FROM files_fts WHERE path=?',(rel,))
            with self.lock:
                self.job['phase']='done'
                self.job['message']='Index terminé'
            self.log.info('Indexation terminée : %s fichiers (%s erreurs)',self.job['done'],self.job['errors'])
        except Exception:
            self.log.exception('Échec indexation')
            with self.lock:
                self.job['phase']='error';self.job['message']='Échec indexation';self.job['errors']+=1
        finally:
            with self.lock:
                self.job['running']=False
                pending=self._pending
                self._pending=False
            if pending:
                try:self.index()
                except StorageUnavailable:self.log.warning('Indexation suspendue / Indexing suspended')
    def search(self,query,tag='',limit=200,allow_path=None):
        q=str(query).strip()[:200];tag=str(tag).strip()[:150]
        if not q and not tag:return []
        with self._connect() as c:
            sql='SELECT f.path,f.name,f.size,f.ext,m.tags FROM files f LEFT JOIN meta m ON f.path=m.path WHERE 1=1'
            args=[]
            for term in q.split()[:8]:
                # ! est le caractère d'échappement LIKE, sans ambiguïté avec les antislashs.
                pattern='%'+term.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
                cond=["f.name LIKE ? ESCAPE '!'", "f.path LIKE ? ESCAPE '!'",
                    "COALESCE(m.comment,'') LIKE ? ESCAPE '!'",
                    "COALESCE(m.tags,'') LIKE ? ESCAPE '!'",
                    "COALESCE(m.author,'') LIKE ? ESCAPE '!'",
                    "COALESCE(m.version,'') LIKE ? ESCAPE '!'"]
                args.extend([pattern]*6)
                if self.fts and re.fullmatch(r'[^\W_]{2,}',term,re.UNICODE):
                    cond.append('f.path IN (SELECT path FROM files_fts WHERE files_fts MATCH ?)')
                    args.append('"'+term.replace('"','""')+'"*')
                else:
                    cond.append("f.content LIKE ? ESCAPE '!'");args.append(pattern)
                # Prise en compte de la recherche textuelle dans les tags hérités.
                cond.append("EXISTS(SELECT 1 FROM meta fm WHERE fm.tags!='' "
                    "AND (fm.path='' OR substr(f.path,1,length(fm.path)+1)=fm.path||'/') "
                    "AND fm.tags LIKE ? ESCAPE '!')")
                args.append(pattern)
                sql+=' AND ('+' OR '.join(cond)+')'
            sql+=' ORDER BY f.name COLLATE NOCASE'
            tag_map={r['path']:r['tags'] for r in c.execute("SELECT path,tags FROM meta WHERE tags!=''")}
            found=[]
            # Un filtre tag ne doit pas être limité avant calcul de l'héritage.
            for row in c.execute(sql,args):
                if allow_path is not None and not allow_path(row['path']):continue
                if not self._exists(row['path']):continue
                merged=self._merge_tags(self._inherited_from_map(row['path'],tag_map),self._parse_tags(row['tags']))
                if tag and not any(value.casefold()==tag.casefold() for value in merged):continue
                found.append({'name':row['name'],'path':row['path'],'size':row['size'],'ext':row['ext'],'tags':', '.join(merged)})
                if len(found)>=limit:break
        return found
    def _exists(self,path):
        try:return self.safe(path).is_file()
        except (OSError,BadPath):return False
    def stats(self):
        # Répartition complète : aucun type n'est perdu quand le tableau de bord
        # regroupe les extensions peu fréquentes dans la ligne « Autres ».
        with self._connect() as c:
            summary=c.execute('SELECT COUNT(*) files,COALESCE(SUM(size),0) size FROM files').fetchone()
            ext=c.execute('SELECT ext,COUNT(*) n FROM files GROUP BY ext ORDER BY n DESC, ext COLLATE NOCASE').fetchall()
            recent=c.execute('SELECT name,path,ext,size,mtime_ns FROM files ORDER BY mtime_ns DESC LIMIT 10').fetchall()
        folders=sum(len(ds) for _,ds,_ in os.walk(self.root))
        return {'files':summary['files'],'bytes':summary['size'],'folders':folders,'extensions':[dict(row) for row in ext],'recent':[dict(row) for row in recent]}
