#!/usr/bin/env python3
"""Fetch the exact installed Pystray source release from PyPI, verify SHA256.
No source archive is executed or extracted. Run on a network-enabled build host.
"""
import hashlib
from importlib import metadata
import json
from pathlib import Path
import urllib.request


def collect(out):
    try: version=metadata.version('pystray')
    except metadata.PackageNotFoundError: return
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(f'https://pypi.org/pypi/pystray/{version}/json',timeout=60) as response:
        data=json.load(response)
    candidates=[x for x in data['urls'] if x['packagetype']=='sdist']
    if len(candidates)!=1: raise RuntimeError('Expected exactly one Pystray source archive')
    item=candidates[0]; name=item['filename']
    if Path(name).name!=name or not item['url'].startswith('https://files.pythonhosted.org/'):
        raise ValueError('Unexpected PyPI source location')
    with urllib.request.urlopen(item['url'],timeout=60) as response: content=response.read(20*1024*1024+1)
    if len(content)>20*1024*1024 or hashlib.sha256(content).hexdigest()!=item['digests']['sha256']:
        raise ValueError('Pystray source checksum/size mismatch')
    (out/name).write_bytes(content)
    (out/(name+'.sha256')).write_text(item['digests']['sha256']+'  '+name+'\n',encoding='ascii')
    (out/'source-origin.json').write_text(json.dumps({'version':version,'url':item['url'],'sha256':item['digests']['sha256']},indent=2),encoding='utf-8')

if __name__=='__main__': collect('build/legal/lgpl-source')
