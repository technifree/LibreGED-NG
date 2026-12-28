"""Recette d'intégration isolée : Linux, openssl, aucun navigateur réel."""
import json, os, re, subprocess, sys, tempfile, urllib.request, urllib.error, ssl, threading, queue, socket
from pathlib import Path
from http.client import HTTPSConnection
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
os.chdir(BASE)
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp); docs=tmp/'Documents existants';docs.mkdir(); (docs/'document.txt').write_text('Conserver ce document',encoding='utf-8')
    bin=tmp/'bin';bin.mkdir();open_cmd=bin/'xdg-open';open_cmd.write_text('#!/bin/sh\nexit 0\n');open_cmd.chmod(0o755)
    env=os.environ.copy();env.update(PYTHONUNBUFFERED='1',PATH=str(bin)+os.pathsep+env['PATH'])
    def start(data,extra=(),port=0):
        proc=subprocess.Popen([sys.executable,'server.py','--installed','--data',str(data),'--port',str(port),*extra],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env)
        q=queue.Queue()
        def reader():
            for line in proc.stdout:q.put(line)
        threading.Thread(target=reader,daemon=True).start()
        return proc,q
    def waitline(proc,q,pattern):
        for _ in range(60):
            if proc.poll() is not None and q.empty():raise AssertionError('process stopped')
            try:line=q.get(timeout=.25)
            except queue.Empty:continue
            m=re.search(pattern,line)
            if m:return m.group(1)
        raise AssertionError('missing line: '+pattern)
    def stop(proc):
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
    def get(url):
        with urllib.request.urlopen(url,timeout=5) as r:return json.load(r)
    data=tmp/'profile';proc,q=start(data)
    try:
        u=waitline(proc,q,r'(http://127\.0\.0\.1:\d+/#\S+)');origin,token=u.split('/#')
        req=urllib.request.Request(origin+'/api/finish',data=json.dumps({'mode':'local','root':str(docs),'create':False}).encode(),headers={'Origin':origin,'X-LibreGED-Setup':token,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=5) as r:assert json.load(r)['ok']
        app_url=waitline(proc,q,r'LibreGED NG \| (http://127\.0\.0\.1:\d+/)')
        result=get(app_url+'api/bootstrap');assert result['auth'] and result['root']==str(docs) and result['version']=='0.8.0-alpha3',result
        assert (docs/'document.txt').read_text()=='Conserver ce document';assert json.loads((data/'profile.json').read_text())['setup']=={'mode':'local'}
        print('PASS: premier lancement via HTTP et document intact',flush=True)
    finally:stop(proc)
    proc,q=start(data,('--no-browser',))
    try:
        app_url=waitline(proc,q,r'LibreGED NG \| (http://127\.0\.0\.1:\d+/)');assert get(app_url+'api/bootstrap')['root']==str(docs)
        print('PASS: redémarrage sans assistant avec profil conservé',flush=True)
    finally:stop(proc)
    old_data=tmp/'old';old_data.mkdir();(old_data/'profile.json').write_text(json.dumps({'schema':1,'root':str(docs)}))
    proc,q=start(old_data,('--no-browser',))
    try:
        app_url=waitline(proc,q,r'LibreGED NG \| (http://127\.0\.0\.1:\d+/)');assert get(app_url+'api/bootstrap')['root']==str(docs)
        assert json.loads((old_data/'profile.json').read_text())=={'schema':1,'root':str(docs)}
        print('PASS: profil 0.2.0 accepté et non réécrit',flush=True)
    finally:stop(proc)
    cert=tmp/'cert.pem';key=tmp/'key.pem';network_data=tmp/'network';network_data.mkdir()
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=ged.example.test','-addext','subjectAltName=DNS:ged.example.test,IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    password='Mot de passe éèà 12345'
    proc,q=start(network_data,(),port)
    try:
        u=waitline(proc,q,r'(http://127\.0\.0\.1:\d+/#\S+)');origin,token=u.split('/#')
        payload={'mode':'network','root':str(docs),'create':False,'hostname':'ged.example.test','cert':str(cert),'key':str(key),'password':password,'confirmation':password}
        headers={'Origin':origin,'X-LibreGED-Setup':token,'Content-Type':'application/json'}
        request=urllib.request.Request(origin+'/api/finish',data=json.dumps(payload).encode(),headers=headers)
        with urllib.request.urlopen(request,timeout=5) as r:assert json.load(r)['ok']
        url=waitline(proc,q,r'LibreGED NG \| (https://ged\.example\.test:\d+/)')
        import time
        for _ in range(20):
            with urllib.request.urlopen(urllib.request.Request(origin+'/api/status',headers=headers),timeout=5) as r:
                status=json.load(r)
            if status['state']=='ready':break
            time.sleep(.1)
        assert status=={'state':'ready','url':url},status
        context=ssl.create_default_context(cafile=str(cert)); host='ged.example.test:'+str(port)
        def req(path,body=None,host_header=host):
            conn=HTTPSConnection('127.0.0.1',port,context=context,timeout=5)
            try:
                headers={'Host':host_header,'Origin':'https://'+host_header,'Content-Type':'application/json'}
                conn.request('POST' if body else 'GET',path,body=json.dumps(body) if body else None,headers=headers)
                r=conn.getresponse();return r.status,json.loads(r.read()),r.getheader('Set-Cookie')
            finally:conn.close()
        assert req('/api/bootstrap')[0]==401
        assert req('/api/bootstrap',host_header='evil.example')[0]==403
        assert req('/api/login',{'username':'admin','password':'wrong'})[0]==401
        status,result,cookie=req('/api/login',{'username':'admin','password':password});assert status==200 and result['ok'] and 'Secure' in cookie
        assert password not in (network_data/'profile.json').read_text()
        print('PASS: démarrage réseau HTTPS, authentification persistante, refus du mauvais hôte et mot de passe',flush=True)
    finally:stop(proc)
    # Le port occupé ne doit pas produire de confirmation mensongère.
    with socket.socket() as blocked:
        blocked.bind(('0.0.0.0',0));blocked.listen();port=blocked.getsockname()[1]
        failed_data=tmp/'blocked';proc,q=start(failed_data,(),port)
        try:
            u=waitline(proc,q,r'(http://127\.0\.0\.1:\d+/#\S+)');origin,token=u.split('/#')
            headers={'Origin':origin,'X-LibreGED-Setup':token,'Content-Type':'application/json'}
            request=urllib.request.Request(origin+'/api/finish',data=json.dumps(payload).encode(),headers=headers)
            with urllib.request.urlopen(request,timeout=5) as r:assert json.load(r)['ok']
            import time
            for _ in range(20):
                with urllib.request.urlopen(urllib.request.Request(origin+'/api/status',headers=headers),timeout=5) as r:status=json.load(r)
                if status['state']=='failed':break
                time.sleep(.1)
            assert status=={'state':'failed'},status
            assert not (failed_data/'profile.json').exists()
            assert proc.wait(timeout=10)!=0
            print('PASS: port occupé, échec signalé et aucun profil enregistré',flush=True)
        finally:stop(proc)
