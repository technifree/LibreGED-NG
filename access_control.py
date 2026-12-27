"""Contrôle d'accès réseau LibreGED : comptes lecteurs/contributeurs et restrictions héritées.

La sécurité s'applique dans les routes HTTP, jamais seulement côté navigateur.
Le mot de passe principal --network reste le compte administrateur historique.
"""
import hashlib
import base64
import binascii
import struct
import json
import re
import secrets
import time

ITERATIONS=480_000
AVATAR_COLORS=frozenset(("blue","teal","plum","rose","amber","slate","green"))
AVATAR_SYMBOLS=frozenset(("👤","🐱","🐶","🦊","🐻","🌿","⭐","🌙","🎸","📚","🦋","🐼"))
USERNAME=re.compile(r'^[a-z][a-z0-9_.-]{2,31}$')

class AccessControl:
    def __init__(self,store,log):
        self.store=store
        self.log=log
        with store.lock,store._connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS access_users (
              username TEXT PRIMARY KEY, salt TEXT NOT NULL, digest TEXT NOT NULL,
              iterations INTEGER NOT NULL, created_at INTEGER NOT NULL,
              role TEXT NOT NULL DEFAULT 'reader');
            CREATE TABLE IF NOT EXISTS access_folders (
              path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS access_grants (
              path TEXT NOT NULL, username TEXT NOT NULL,
              PRIMARY KEY (path,username));
            CREATE INDEX IF NOT EXISTS access_grants_user ON access_grants(username);
            CREATE TABLE IF NOT EXISTS access_deleted (
                trash_id TEXT PRIMARY KEY, rules_json TEXT NOT NULL);

            ''')
            # Migration automatique des bases 0.1.26 : anciens comptes en lecture seule.
            cols={row['name'] for row in db.execute('PRAGMA table_info(access_users)')}
            if 'role' not in cols:
                db.execute("ALTER TABLE access_users ADD COLUMN role TEXT NOT NULL DEFAULT 'reader'")
            for column,ddl in {
                'enabled':"INTEGER NOT NULL DEFAULT 1",
                'failed_count':"INTEGER NOT NULL DEFAULT 0",
                'locked_until':"INTEGER NOT NULL DEFAULT 0",
                'last_login_at':"INTEGER NOT NULL DEFAULT 0",
            }.items():
                if column not in cols:
                    db.execute('ALTER TABLE access_users ADD COLUMN '+column+' '+ddl)
            db.execute('''CREATE TABLE IF NOT EXISTS access_profiles (
              username TEXT PRIMARY KEY, display_name TEXT NOT NULL DEFAULT '',
              avatar_style TEXT NOT NULL DEFAULT 'initials',
              avatar_color TEXT NOT NULL DEFAULT 'blue',
              avatar_symbol TEXT NOT NULL DEFAULT '👤', avatar_data BLOB)''')
            db.execute("INSERT OR IGNORE INTO access_profiles(username,display_name) VALUES('admin','Administrateur')")

    @staticmethod
    def normalize(username):
        if not isinstance(username,str):raise ValueError('Identifiant incorrect')
        value=username.strip().lower()
        if value=='admin' or not USERNAME.fullmatch(value):
            raise ValueError('Identifiant : 3 à 32 caractères minuscules, chiffres, ., _ ou - ; « admin » est réservé')
        return value

    @staticmethod
    def hash_password(password,salt=None):
        if not isinstance(password,str) or len(password)<8 or len(password)>256:
            raise ValueError('Mot de passe : entre 8 et 256 caractères')
        salt=salt or secrets.token_bytes(24)
        return salt.hex(),hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,ITERATIONS).hex()

    def users(self):
        with self.store._connect() as db:
            rows=db.execute("""SELECT u.username,u.role,u.created_at,u.enabled,u.locked_until,u.last_login_at,
                COALESCE(p.display_name,'') AS display_name,
                COALESCE(p.avatar_style,'initials') AS avatar_style,
                COALESCE(p.avatar_color,'blue') AS avatar_color,
                COALESCE(p.avatar_symbol,'👤') AS avatar_symbol,
                CASE WHEN LENGTH(p.avatar_data)>0 THEN 1 ELSE 0 END AS has_photo
                FROM access_users u LEFT JOIN access_profiles p ON p.username=u.username
                ORDER BY u.username""").fetchall()
        return [dict(row) for row in rows]

    def profile_for(self,username):
        if username!='admin':
            try:name=self.normalize(username)
            except ValueError:return None
        else:name='admin'
        with self.store._connect() as db:
            if name=='admin':
                row=db.execute("""SELECT 'admin' AS username, 'admin' AS role, 1 AS enabled,
                    0 AS locked_until, 0 AS last_login_at,
                    COALESCE(p.display_name,'Administrateur') AS display_name,
                    COALESCE(p.avatar_style,'initials') AS avatar_style,
                    COALESCE(p.avatar_color,'blue') AS avatar_color,
                    COALESCE(p.avatar_symbol,'👤') AS avatar_symbol,
                    CASE WHEN LENGTH(p.avatar_data)>0 THEN 1 ELSE 0 END AS has_photo
                    FROM access_profiles p WHERE p.username='admin'""").fetchone()
            else:
                row=db.execute("""SELECT u.username,u.role,u.enabled,u.locked_until,u.last_login_at,
                    COALESCE(p.display_name,'') AS display_name,
                    COALESCE(p.avatar_style,'initials') AS avatar_style,
                    COALESCE(p.avatar_color,'blue') AS avatar_color,
                    COALESCE(p.avatar_symbol,'👤') AS avatar_symbol,
                    CASE WHEN LENGTH(p.avatar_data)>0 THEN 1 ELSE 0 END AS has_photo
                    FROM access_users u LEFT JOIN access_profiles p ON p.username=u.username
                    WHERE u.username=?""",(name,)).fetchone()
        return dict(row) if row else None

    def photo_for(self,username):
        if self.profile_for(username) is None:return None
        with self.store._connect() as db:
            row=db.execute("SELECT avatar_style,avatar_data FROM access_profiles WHERE username=?",(username,)).fetchone()
        return bytes(row['avatar_data']) if row and row['avatar_style']=='photo' and row['avatar_data'] else None

    @staticmethod
    def checked_display_name(value):
        if not isinstance(value,str):raise ValueError('Nom affiché invalide')
        name=value.strip()
        if not name or len(name)>60 or any(ord(c)<32 or ord(c)==127 for c in name):
            raise ValueError('Nom affiché : entre 1 et 60 caractères, sans caractères de contrôle')
        return name

    @staticmethod
    def checked_photo(encoded):
        if not isinstance(encoded,str) or not encoded.startswith('data:image/png;base64,'):
            raise ValueError('Photo : image PNG uniquement')
        try:blob=base64.b64decode(encoded.partition(',')[2],validate=True)
        except (binascii.Error,ValueError):raise ValueError('Photo corrompue')
        if len(blob)>256*1024 or len(blob)<33 or blob[:8]!=b'\x89PNG\r\n\x1a\n' or blob[12:16]!=b'IHDR':
            raise ValueError('Photo invalide (PNG de 256 Ko maximum)')
        width,height=struct.unpack('>II',blob[16:24])
        if not (1<=width<=512 and 1<=height<=512):raise ValueError('Photo : dimensions maximales 512 × 512')
        return blob

    def update_profile(self,username,data):
        if username!='admin':name=self.normalize(username)
        else:name='admin'
        if not isinstance(data,dict):raise ValueError('Données de profil invalides')
        permitted={'display_name','avatar_style','avatar_color','avatar_symbol','avatar_data'}
        if set(data)-permitted:raise ValueError('Champ de profil inconnu')
        if not data:raise ValueError('Aucune modification de profil')
        with self.store.lock,self.store._connect() as db:
            if name!='admin' and not db.execute('SELECT 1 FROM access_users WHERE username=?',(name,)).fetchone():
                raise ValueError('Compte introuvable')
            db.execute('INSERT OR IGNORE INTO access_profiles(username,display_name) VALUES(?,?)',(name,name))
            row=db.execute('SELECT * FROM access_profiles WHERE username=?',(name,)).fetchone()
            display=self.checked_display_name(data['display_name']) if 'display_name' in data else row['display_name']
            style=data.get('avatar_style',row['avatar_style'])
            color=data.get('avatar_color',row['avatar_color'])
            symbol=data.get('avatar_symbol',row['avatar_symbol'])
            if style not in ('initials','symbol','photo') or color not in AVATAR_COLORS or symbol not in AVATAR_SYMBOLS:
                raise ValueError('Avatar ou couleur incorrect')
            photo=row['avatar_data']
            if 'avatar_data' in data:
                photo=self.checked_photo(data['avatar_data']) if data['avatar_data'] is not None else None
            if style=='photo' and not photo:raise ValueError('Sélectionnez une photo avant de choisir cet avatar')
            if style!='photo':photo=None
            db.execute('''UPDATE access_profiles SET display_name=?,avatar_style=?,avatar_color=?,avatar_symbol=?,avatar_data=?
                WHERE username=?''',(display,style,color,symbol,photo,name))
        self.log.info('Profil mis à jour : %s',name)
        return self.profile_for(name)

    def set_enabled(self,username,enabled):
        name=self.normalize(username)
        if type(enabled) is not bool:raise ValueError('Statut de compte invalide')
        with self.store.lock,self.store._connect() as db:
            result=db.execute('UPDATE access_users SET enabled=?,failed_count=0,locked_until=0 WHERE username=?',
                              (int(enabled),name))
            if result.rowcount!=1:raise ValueError('Compte introuvable')
        self.log.warning('Compte %s : %s',name,'activé' if enabled else 'désactivé')

    def unlock_user(self,username):
        name=self.normalize(username)
        with self.store.lock,self.store._connect() as db:
            result=db.execute('UPDATE access_users SET failed_count=0,locked_until=0 WHERE username=?',(name,))
            if result.rowcount!=1:raise ValueError('Compte introuvable')
        self.log.warning('Compte déverrouillé : %s',name)

    def rename_user(self,old,new):
        old=self.normalize(old);new=self.normalize(new)
        if old==new:return new
        with self.store.lock,self.store._connect() as db:
            if db.execute('SELECT 1 FROM access_users WHERE username=?',(new,)).fetchone():
                raise ValueError('Cet identifiant existe déjà')
            result=db.execute('UPDATE access_users SET username=? WHERE username=?',(new,old))
            if result.rowcount!=1:raise ValueError('Compte introuvable')
            db.execute('UPDATE access_grants SET username=? WHERE username=?',(new,old))
            db.execute('UPDATE access_profiles SET username=? WHERE username=?',(new,old))
            for row in db.execute('SELECT trash_id,rules_json FROM access_deleted').fetchall():
                rules=json.loads(row['rules_json']);updated=False
                for item in rules:
                    users=item.get('users',[])
                    if old in users:
                        item['users']=[new if user==old else user for user in users]
                        updated=True
                if updated:
                    db.execute('UPDATE access_deleted SET rules_json=? WHERE trash_id=?',(json.dumps(rules),row['trash_id']))
        self.log.warning('Compte renommé : %s → %s',old,new)
        return new

    def verify_login(self,username,password):
        # Verrouillage individuel : 5 échecs en 15 minutes, réinitialisable par admin.
        try:name=self.normalize(username)
        except ValueError:return False
        if not isinstance(password,str):return False
        now=int(time.time())
        with self.store.lock,self.store._connect() as db:
            row=db.execute('SELECT * FROM access_users WHERE username=?',(name,)).fetchone()
            if not row or not row['enabled'] or row['locked_until']>now:return False
            try:
                digest=hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(row['salt']),int(row['iterations']))
                valid=secrets.compare_digest(digest.hex(),row['digest'])
            except (ValueError,TypeError):valid=False
            if valid:
                db.execute('UPDATE access_users SET failed_count=0,locked_until=0,last_login_at=? WHERE username=?',(now,name))
                return True
            # Un verrouillage expiré redémarre avec un nouveau compteur.
            previous=0 if row['locked_until'] and row['locked_until']<=now else int(row['failed_count'])
            count=previous+1
            locked=now+15*60 if count>=5 else 0
            db.execute('UPDATE access_users SET failed_count=?,locked_until=? WHERE username=?',(count,locked,name))
        if locked:self.log.warning('Compte verrouillé après tentatives : %s',name)
        return False


    @staticmethod
    def checked_role(role):
        if role not in ('reader','contributor'):
            raise ValueError('Rôle inconnu')
        return role

    def create_user(self,username,password,role='reader'):
        name=self.normalize(username);salt,digest=self.hash_password(password)
        role=self.checked_role(role)
        with self.store.lock,self.store._connect() as db:
            db.execute('INSERT INTO access_users(username,salt,digest,iterations,created_at,role) VALUES(?,?,?,?,?,?)',
                       (name,salt,digest,ITERATIONS,int(time.time()),role))
        with self.store.lock,self.store._connect() as db:
            db.execute('INSERT OR IGNORE INTO access_profiles(username,display_name) VALUES(?,?)',(name,name))
        self.log.info('Compte créé : %s (rôle %s)',name,role)
        return name

    def set_role(self,username,role):
        name=self.normalize(username);role=self.checked_role(role)
        with self.store.lock,self.store._connect() as db:
            result=db.execute('UPDATE access_users SET role=? WHERE username=?',(role,name))
            if result.rowcount!=1:raise ValueError('Compte introuvable')
        self.log.info('Rôle de %s défini : %s',name,role)
        return role

    def role_for(self,username):
        if username=='admin':return 'admin'
        with self.store._connect() as db:
            row=db.execute('SELECT role FROM access_users WHERE username=?',(username,)).fetchone()
        return row['role'] if row else None

    def can_deposit(self,username,folder,rules=None):
        if username=='admin':return True
        return self.role_for(username)=='contributor' and self.can_read(username,folder,rules)

    def reset_password(self,username,password):
        name=self.normalize(username);salt,digest=self.hash_password(password)
        with self.store.lock,self.store._connect() as db:
            cursor=db.execute('UPDATE access_users SET salt=?,digest=?,iterations=?,failed_count=0,locked_until=0 WHERE username=?',
                              (salt,digest,ITERATIONS,name))
            if cursor.rowcount!=1:raise ValueError('Compte introuvable')
        self.log.info('Mot de passe lecteur renouvelé : %s',name)

    def delete_user(self,username):
        name=self.normalize(username)
        with self.store.lock,self.store._connect() as db:
            db.execute('DELETE FROM access_grants WHERE username=?',(name,))
            cursor=db.execute('DELETE FROM access_users WHERE username=?',(name,))
            db.execute('DELETE FROM access_profiles WHERE username=?',(name,))
            if cursor.rowcount!=1:raise ValueError('Compte introuvable')
        self.log.info('Compte lecteur supprimé : %s',name)

    def verify(self,username,password):
        if not isinstance(password,str):return False
        try:name=self.normalize(username)
        except ValueError:return False
        with self.store._connect() as db:
            row=db.execute('SELECT salt,digest,iterations FROM access_users WHERE username=?',(name,)).fetchone()
        if not row:return False
        key=hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(row['salt']),int(row['iterations']))
        return secrets.compare_digest(key.hex(),row['digest'])

    def access_rules(self):
        """Un dossier restreint doit autoriser l'utilisateur à CHAQUE niveau d'ancêtre.
        Ainsi, aucun sous-dossier ne peut rouvrir une branche privée.
        """
        with self.store.lock,self.store._connect() as db:
            rules={r['path']:set() for r in db.execute('SELECT path FROM access_folders')}
            for r in db.execute('SELECT path,username FROM access_grants'):
                if r['path'] in rules:rules[r['path']].add(r['username'])
        return rules

    def can_read(self,username,relative,rules=None):
        if username=='admin':return True
        rel=self.store.rel(relative)
        rules=self.access_rules() if rules is None else rules
        parts=rel.split('/') if rel else []
        for i in range(1,len(parts)+1):
            path='/'.join(parts[:i])
            if path in rules and username not in rules[path]:return False
        return True

    def folder_access(self,relative):
        path=self.store.safe(relative)
        if path==self.store.root or not path.is_dir():raise ValueError('Sélectionnez un sous-dossier')
        rel=self.store.rel(relative)
        rules=self.access_rules()
        return {'path':rel,'restricted':rel in rules,'users':sorted(rules.get(rel,set())),
                'inherited_restrictions':[p for p in self.store._parent_paths(rel) if p in rules]}

    def set_folder_access(self,relative,restricted,users):
        path=self.store.safe(relative)
        if path==self.store.root or not path.is_dir():raise ValueError('Sélectionnez un sous-dossier')
        if not isinstance(restricted,bool) or not isinstance(users,list) or len(users)>200:
            raise ValueError('Paramètres d’accès incorrects')
        rel=self.store.rel(relative)
        parsed=set(self.normalize(u) for u in users)
        with self.store.lock,self.store._connect() as db:
            known={r['username'] for r in db.execute('SELECT username FROM access_users')}
            if not parsed.issubset(known):raise ValueError('Un compte sélectionné n’existe plus')
            db.execute('DELETE FROM access_grants WHERE path=?',(rel,))
            db.execute('DELETE FROM access_folders WHERE path=?',(rel,))
            if restricted:
                db.execute('INSERT INTO access_folders(path) VALUES(?)',(rel,))
                db.executemany('INSERT INTO access_grants(path,username) VALUES(?,?)',[(rel,u) for u in sorted(parsed)])
        self.log.warning('Droits du dossier %s modifiés : restreint=%s, lecteurs=%s',rel,restricted,','.join(sorted(parsed)))
        return self.folder_access(rel)

    def move_path(self,old,new):
        with self.store.lock,self.store._connect() as db:
            rows=db.execute('SELECT path FROM access_folders WHERE path=? OR substr(path,1,?)=?',
                            (old,len(old)+1,old+'/')).fetchall()
            for row in rows:
                previous=row['path'];target=new+previous[len(old):]
                db.execute('UPDATE access_folders SET path=? WHERE path=?',(target,previous))
                db.execute('UPDATE access_grants SET path=? WHERE path=?',(target,previous))

    def store_deleted_path(self,trash_id,old):
        """Save ACLs when a folder goes to the recycle bin, then remove live ACLs."""
        with self.store.lock,self.store._connect() as db:
            rows=db.execute('SELECT path FROM access_folders WHERE path=? OR substr(path,1,?)=?',
                            (old,len(old)+1,old+'/')).fetchall()
            backup=[]
            for row in rows:
                path=row['path'];users=[r['username'] for r in db.execute('SELECT username FROM access_grants WHERE path=?',(path,))]
                backup.append({'path':path,'users':users})
            db.execute('INSERT OR REPLACE INTO access_deleted(trash_id,rules_json) VALUES(?,?)',
                       (trash_id,json.dumps(backup)))
            for item in backup:
                db.execute('DELETE FROM access_grants WHERE path=?',(item['path'],))
                db.execute('DELETE FROM access_folders WHERE path=?',(item['path'],))

    def restore_deleted_path(self,trash_id):
        """Restore restrictions BEFORE the files are placed back in the library."""
        with self.store.lock,self.store._connect() as db:
            row=db.execute('SELECT rules_json FROM access_deleted WHERE trash_id=?',(trash_id,)).fetchone()
            if not row:return
            known={r['username'] for r in db.execute('SELECT username FROM access_users')}
            for info in json.loads(row['rules_json']):
                path=info['path']
                self.store.rel(path)
                db.execute('INSERT OR IGNORE INTO access_folders(path) VALUES(?)',(path,))
                db.executemany('INSERT OR IGNORE INTO access_grants(path,username) VALUES(?,?)',
                               [(path,u) for u in info['users'] if u in known])

    def finish_restoration(self,trash_id):
        with self.store.lock,self.store._connect() as db:
            db.execute('DELETE FROM access_deleted WHERE trash_id=?',(trash_id,))

    def cancel_restoration(self,trash_id):
        """Rollback access rules if filesystem restoration failed."""
        with self.store.lock,self.store._connect() as db:
            row=db.execute('SELECT rules_json FROM access_deleted WHERE trash_id=?',(trash_id,)).fetchone()
            if not row:return
            for info in json.loads(row['rules_json']):
                db.execute('DELETE FROM access_grants WHERE path=?',(info['path'],))
                db.execute('DELETE FROM access_folders WHERE path=?',(info['path'],))
