#!/usr/bin/env python3
"""Fetch Pystray source evidence from PyPI or Debian, verify SHA256.
No source archive is executed or extracted. Run on a network-enabled build host.
"""
import hashlib
from importlib import metadata
import json
import re
from pathlib import Path
import urllib.request


def collect(out):
    try: version=metadata.version('pystray')
    except metadata.PackageNotFoundError: return
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    verified = out / 'source-origin.json'
    if verified.is_file():
        evidence = json.loads(verified.read_text())
        if (evidence.get('correspondence_verified') is True
                and evidence.get('version') == version):
            archive = out / 'pystray_0.19.5.orig.tar.gz'
            if (archive.is_file() and
                    hashlib.sha256(archive.read_bytes()).hexdigest()
                    == evidence.get('sha256')):
                return
    with urllib.request.urlopen(f'https://pypi.org/pypi/pystray/{version}/json',timeout=60) as response:
        data=json.load(response)
    candidates=[x for x in data['urls'] if x['packagetype']=='sdist']
    origin = 'PyPI'
    if len(candidates) == 1:
        item = candidates[0]
    elif not candidates and version == '0.19.5':
        # Upstream source tarball packaged by Debian; PyPI has wheel only.
        base = 'https://deb.debian.org/debian/pool/main/p/pystray/'
        name = 'pystray_0.19.5.orig.tar.gz'
        dsc_url = base + 'pystray_0.19.5-1.dsc'
        with urllib.request.urlopen(dsc_url, timeout=60) as response:
            dsc = response.read(256 * 1024 + 1)
        if len(dsc) > 256 * 1024:
            raise ValueError('Unexpected Debian descriptor size')
        section = re.search(r'^Checksums-Sha256:\s*\n((?:[ \t]+[^\n]+\n)+)', dsc.decode('utf-8'), re.M)
        if not section:
            raise ValueError('Missing Debian SHA256 checksums')
        rows = [line.split() for line in section.group(1).splitlines()]
        matches = [r for r in rows if len(r) == 3 and r[2] == name and re.fullmatch(r'[0-9a-f]{64}', r[0])]
        if len(matches) != 1:
            raise ValueError('Missing or ambiguous Debian source checksum')
        item = {'filename': name, 'url': base + name, 'digests': {'sha256': matches[0][0]}}
        origin = 'Debian upstream orig tarball (descriptor fetched over HTTPS; signature not verified)'
        (out / 'debian-source.dsc').write_bytes(dsc)
    else:
        raise RuntimeError(f'No unambiguous supported source archive for Pystray {version}')
    name = item['filename']
    if Path(name).name != name or not item['url'].startswith(('https://files.pythonhosted.org/', 'https://deb.debian.org/debian/pool/main/p/pystray/')):
        raise ValueError('Unexpected source location')
    with urllib.request.urlopen(item['url'],timeout=60) as response: content=response.read(20*1024*1024+1)
    if len(content)>20*1024*1024 or hashlib.sha256(content).hexdigest()!=item['digests']['sha256']:
        raise ValueError('Pystray source checksum/size mismatch')
    (out/name).write_bytes(content)
    (out/(name+'.sha256')).write_text(item['digests']['sha256']+'  '+name+'\n',encoding='ascii')
    (out/'source-origin.json').write_text(json.dumps({'version':version,'url':item['url'],'sha256':item['digests']['sha256'],'origin':origin,'correspondence_verified':False},indent=2),encoding='utf-8')

if __name__=='__main__': collect('build/legal/lgpl-source')
