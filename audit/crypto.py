import concurrent.futures, hashlib, io, json, pathlib, re, subprocess, sys, tarfile, tomllib, urllib.request, zipfile
P=pathlib.Path; out=P('evidence/cryptography'); out.mkdir(parents=True,exist_ok=True)
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'LibreGED-redistribution-review/1.0'})
    for i in range(3):
        try:
            with urllib.request.urlopen(req,timeout=90) as r: return r.read()
        except Exception:
            if i==2: raise

def sha(b): return hashlib.sha256(b).hexdigest()
def save(p,b): p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b)
app=next(P('input').rglob('LibreGED-NG-1.0.1-x86_64.AppImage')).resolve(); app.chmod(0o755)
work=P('crypto-work'); work.mkdir(exist_ok=True)
subprocess.run([str(app),'--appimage-extract'],cwd=work,stdout=subprocess.DEVNULL,check=True)
binaries=list(work.rglob('_rust*.so')); assert len(binaries)==1,binaries
actual=sha(binaries[0].read_bytes()); print('Distributed extension SHA256:',actual,flush=True)
meta=json.loads(get('https://pypi.org/pypi/cryptography/51.0.1/json'))
match=None
for item in meta['urls']:
    name=item['filename']
    if not (name.endswith('.whl') and 'manylinux' in name and 'x86_64' in name and 'abi3' in name): continue
    b=get(item['url']); assert sha(b)==item['digests']['sha256']
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        if any(sha(z.read(n))==actual for n in z.namelist() if '/_rust' in n and n.endswith('.so')):
            match=item; save(work/name,b)
            for n in z.namelist():
                if '.dist-info/' in n and (re.search(r'license|notice|sbom|metadata',n,re.I)) and not n.endswith('/'):
                    save(out/'wheel-metadata'/n,z.read(n))
            break
assert match, 'No exact PyPI wheel match; inspect build provenance rather than guessing.'
(out/'wheel-origin.json').write_text(json.dumps({'wheel':match,'extension_sha256':actual},indent=2))
subprocess.run([sys.executable,'-m','pip','install',str(work/match['filename'])],check=True)
from cryptography.hazmat.backends.openssl.backend import backend
version=backend.openssl_version_text(); print(version,flush=True); (out/'openssl-version.txt').write_text(version+'\n')
m=re.match(r'OpenSSL (\d+\.\d+\.\d+[a-z]?)\b',version); assert m,version
v=m.group(1); save(out/'openssl'/'LICENSE.txt',get(f'https://raw.githubusercontent.com/openssl/openssl/openssl-{v}/LICENSE.txt'))
sdist=next(x for x in meta['urls'] if x['packagetype']=='sdist'); b=get(sdist['url']); assert sha(b)==sdist['digests']['sha256']
with tarfile.open(fileobj=io.BytesIO(b)) as t:
    locks=[x for x in t.getmembers() if x.name.endswith('/Cargo.lock')]; assert locks,'Cargo.lock absent'
    packages={}
    for i,l in enumerate(locks):
        data=t.extractfile(l).read(); save(out/f'Cargo-{i}.lock',data)
        for p in tomllib.loads(data.decode())['package']:
            if p.get('source','').startswith('registry+'): packages[(p['name'],p['version'])]=p
            elif p.get('source'): print('REVIEW non-registry:',p,flush=True)
(out/'sdist-origin.json').write_text(json.dumps(sdist,indent=2))
def collect(p):
    n,v=p['name'],p['version']; base=out/'crates'/f'{n}-{v}'; b=get(f'https://static.crates.io/crates/{n}/{n}-{v}.crate'); assert sha(b)==p['checksum'],(n,v)
    files=[]; license_expr=''
    with tarfile.open(fileobj=io.BytesIO(b)) as t:
        for x in t.getmembers():
            if not x.isfile(): continue
            rel=pathlib.PurePosixPath(x.name).parts[1:]
            if not rel or '..' in rel: continue
            if len(rel)==1 and rel[0]=='Cargo.toml':
                data=t.extractfile(x).read(); save(base/'Cargo.toml',data); license_expr=tomllib.loads(data.decode()).get('package',{}).get('license','')
            elif re.match(r'(?i)^(licen[cs]e|copying|notice|copyright|unlicense|authors)',rel[-1]):
                save(base.joinpath(*rel),t.extractfile(x).read()); files.append('/'.join(rel))
    return {'name':n,'version':v,'license':license_expr,'files':files,'checksum':p['checksum']}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: inventory=list(pool.map(collect,packages.values()))
(out/'crate-inventory.json').write_text(json.dumps(inventory,indent=2)); print('Crates collected:',len(inventory)); print('Review missing license files:',[(p['name'],p['version']) for p in inventory if not p['files']])
(out/'REVIEW.txt').write_text('Conservative Cargo.lock inventory includes build/dev/target-specific dependencies; not proof all are linked. Review wheel SBOM if present, Rust toolchain notices, OpenSSL and crates with missing or custom licenses. No automatic legal approval.\n')
