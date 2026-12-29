#!/usr/bin/env python3
"""Exercise the actual portable launcher, data, metadata and backup after a move.
Without --archive-dir use the source launcher in an explicitly marked temp folder.
All writes are confined to disposable directories, including fallback user homes.
"""
import argparse
import http.cookiejar
import json
import os
import queue
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from portable_mode import MARKER, CONTENT, PREFIX
from build_portable import init_folder


def command(folder, frozen):
    if not frozen:
        return [sys.executable,str(ROOT/'libreged_launcher.py'),'--data',str(folder/'Data')]
    if sys.platform=='win32':return [str(folder/'LibreGED-NG.exe')]
    if sys.platform=='darwin':return [str(folder/'LibreGED NG Portable.app/Contents/MacOS/LibreGED-NG')]
    images=list(folder.glob('*.AppImage')); assert len(images)==1
    return [str(images[0]),'--appimage-extract-and-run']


def extract(archive_dir,destination):
    if sys.platform=='win32':
        files=list(archive_dir.glob('*-portable.zip'));assert len(files)==1,files
        with zipfile.ZipFile(files[0]) as z: z.extractall(destination)
    elif sys.platform=='darwin':
        files=list(archive_dir.glob('*-portable.zip'));assert len(files)==1,files
        subprocess.run(['ditto','-x','-k',str(files[0]),str(destination)],check=True)
    else:
        files=list(archive_dir.glob('*-portable.tar.gz'));assert len(files)==1,files
        with tarfile.open(files[0],'r:gz') as archive:archive.extractall(destination,filter='data')
    return destination/'LibreGED-NG-Portable'


def session(folder, fake_home, frozen, first):
    env=dict(os.environ, HOME=str(fake_home), USERPROFILE=str(fake_home), LOCALAPPDATA=str(fake_home/'local'), XDG_DATA_HOME=str(fake_home/'share'), PYTHONUNBUFFERED='1', PYTHONUTF8='1')
    env.pop('APPIMAGE',None)
    args=command(folder,frozen)+['--no-browser','--desktop-ui','--desktop-pipe','--port','0']
    proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=fake_home,env=env)
    lines=queue.Queue(); log=[]
    def reader():
        for raw in proc.stdout:
            line=raw.decode('utf-8',errors='replace').strip();log.append(line);lines.put(line)
    thread=threading.Thread(target=reader,daemon=True);thread.start()
    try:
        deadline=time.monotonic()+80
        while time.monotonic()<deadline:
            if proc.poll() is not None: raise RuntimeError('Engine stopped: '+ '\n'.join(log))
            try: line=lines.get(timeout=.25)
            except queue.Empty:continue
            if line.startswith('Desktop interface ready : '):
                url=line.split(' : ',1)[1].rstrip('/');break
        else: raise RuntimeError('Engine startup timeout: '+'\n'.join(log))
        assert url.startswith('http://127.0.0.1:'),url
        browser=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        csrf=None
        def request(endpoint, payload=None):
            headers={} if payload is None else {'Content-Type':'application/json','Origin':url,'X-LibreGED-CSRF':csrf}
            req=urllib.request.Request(url+'/api/'+endpoint,data=None if payload is None else json.dumps(payload).encode('utf-8'),headers=headers)
            with browser.open(req,timeout=20) as response:return json.load(response)
        state=request('bootstrap');csrf=state['csrf']
        legal=request('legal')['documents']
        item=next(x for x in legal if x['title']=='LICENSE')
        assert 'MIT License' in request('legal/document?id='+str(item['id']))['text']
        if frozen:assert any('/' in x['title'] for x in legal), 'Missing bundled notices'
        assert not state['network'] and Path(state['root']).samefile(folder/'Documents'),state
        assert json.loads((folder/'Data/profile.json').read_text(encoding='utf-8'))['root']==PREFIX+'Documents'
        if first:
            request('meta',{'path':'document.txt','meta':{'tags':'portable, photo','author':'Test portable'}})
            request('backups',{'action':'configure','directory':str(folder/'Sauvegardes'),'enabled':False,'frequency':'daily','hour':'22:00','retention':2})
            request('backups',{'action':'start'})
            deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                status=request('backups')
                if status['status']['state']=='success':break
                if status['status']['state']=='error':raise RuntimeError(str(status))
                time.sleep(.15)
            else:raise RuntimeError('Backup timeout')
        meta=request('meta?path=document.txt')['meta'];assert meta['tags']=='portable, photo' and meta['author']=='Test portable',meta
        status=request('backups');assert Path(status['config']['directory']).samefile(folder/'Sauvegardes'),status
        archive=Path(status['history'][0]['path']);assert archive.is_file() and archive.parent.samefile(folder/'Sauvegardes'),status
        assert (folder/'Documents/document.txt').read_text(encoding='utf-8')=='Portable document'
        cfg=json.loads((folder/'Data/backup-settings.json').read_text(encoding='utf-8'));assert cfg['directory']==PREFIX+'Sauvegardes'
        assert cfg['history'][0]['path'].startswith(PREFIX+'Sauvegardes/')
        assert not any((fake_home/p).exists() for p in ('local/LibreGED-NG','share/LibreGED-NG','Library/Application Support/LibreGED-NG'))
    finally:
        if proc.poll() is None:
            proc.stdin.write(b'QUIT\n');proc.stdin.flush();proc.stdin.close()
            try: code=proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait();raise RuntimeError('Portable shutdown timeout')
            if code!=0:raise RuntimeError('Portable shutdown failed: '+str(code)+'\n'+'\n'.join(log))
        if proc.stdin and not proc.stdin.closed:proc.stdin.close()
        thread.join(timeout=3);proc.stdout.close()


def run(archive_dir=None):
    with tempfile.TemporaryDirectory(prefix='libreged-portable-test-') as name:
        temp=Path(name).resolve();original=temp/'Original';original.mkdir();fake_home=temp/'Isolated home';fake_home.mkdir()
        if archive_dir:folder=extract(archive_dir,original)
        else:folder=original/'LibreGED-NG-Portable';init_folder(folder)
        assert (folder/MARKER).read_text(encoding='ascii')==CONTENT
        for name in ('Data','Documents','Sauvegardes'):
            assert (folder/name).is_dir() and not any((folder/name).iterdir()), f'Non-empty initial portable directory: {name}'
        (folder/'Documents/document.txt').write_text('Portable document',encoding='utf-8')
        session(folder,fake_home,bool(archive_dir),True)
        print('PASS: portable profile, metadata and backup stored with the application',flush=True)
        moved=temp/'Moved folder with spaces';shutil.move(str(folder),str(moved))
        assert not folder.exists()
        session(moved,fake_home,bool(archive_dir),False)
        print('PASS: moved whole folder; reopened original document, tags, backup settings and history',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--archive-dir',type=Path)
    args=parser.parse_args();run(args.archive_dir.resolve() if args.archive_dir else None)
