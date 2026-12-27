#!/usr/bin/env python3
"""Migration contrôlée de LibreGED 2.x vers LibreGED Web.
Ne supprime ni n'écrase aucun élément de l'ancienne application.
"""
import argparse
from contextlib import closing
import logging
from pathlib import Path
import shutil
import sqlite3
from storage import Store,BadPath

def main():
    p=argparse.ArgumentParser(description='Migration LibreGED 2.x -> LibreGED Web')
    p.add_argument('--source',required=True,help='Répertoire de LibreGED 2.x (contient files/ et ged.db)')
    p.add_argument('--root',default=str(Path(__file__).resolve().parent/'Documents'),help='Bibliothèque de destination')
    p.add_argument('--data',default=str(Path(__file__).resolve().parent/'data'),help='Données de destination')
    p.add_argument('--apply',action='store_true',help='Effectuer la migration ; par défaut : simulation')
    args=p.parse_args()
    source=Path(args.source).expanduser().resolve()
    old_files=source/'files';old_db=source/'ged.db'
    dest=Path(args.root).expanduser().resolve()
    if not old_files.is_dir():p.error('Le dossier source/files est introuvable')
    if dest.is_relative_to(old_files) and dest!=old_files:p.error('Destination à l’intérieur de la source : refusé')
    if old_files.is_relative_to(dest) and dest!=old_files:p.error('Destination contenant le dossier source : refusé')
    dry=not args.apply
    print('MIGRATION', '(SIMULATION)' if dry else '(EXÉCUTION)')
    print('Source :',old_files,'\nDestination :',dest)
    log=logging.getLogger('Migration')
    if not log.handlers:log.addHandler(logging.StreamHandler())
    store=Store(dest,args.data,log) if not dry else None
    copied=skipped=errors=0
    for directory,dirs,files in __import__('os').walk(old_files,followlinks=False):
        dirs[:]=[d for d in dirs if not (Path(directory)/d).is_symlink()]
        for name in files:
            src=Path(directory)/name
            if src.is_symlink():skipped+=1;continue
            relative=src.relative_to(old_files).as_posix()
            try:
                dst=(store.safe(relative,True) if store else dest/relative)
                if dst.exists():skipped+=1;continue
                if not dry:
                    dst.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(src,dst)
                copied+=1
            except (BadPath,OSError) as exc:
                errors+=1;print('Échec',relative,exc)
    count=0
    if old_db.is_file():
        uri=old_db.as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True)) as old, old:
            old.row_factory=sqlite3.Row
            tables=[r[0] for r in old.execute('SELECT name FROM sqlite_master WHERE type="table"')]
            if 'document_metadata' in tables:
                for row in old.execute('SELECT document_path,author,tags,comment,version FROM document_metadata'):
                    data=dict(row);rel=str(data.pop('document_path') or '').replace('\\','/')
                    if not rel or rel.startswith('/') or '..' in Path(rel).parts:continue
                    if not dry:
                        try:
                            target=store.safe(rel)
                            if not target.is_file():continue
                            store.set_metadata(rel,data)
                        except (BadPath,OSError):continue
                    count+=1
            else:print('Base 2.x sans table document_metadata : aucune métadonnée à migrer')
    else:print('Ancienne base ged.db absente : seuls les fichiers seront migrés')
    print(f'Bilan : {copied} fichier(s) à copier/copiés, {skipped} déjà présents/ignorés, {errors} erreur(s), {count} jeux de métadonnées à importer/importés')
    print('Aucun document source supprimé. Pour indexer : lancer LibreGED Web.')
    if dry:print('Pour exécuter réellement, ajouter --apply à la commande.')

if __name__=='__main__':main()
