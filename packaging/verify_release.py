#!/usr/bin/env python3
"""Read-only validation of the ten original LibreGED release packages.
Checks hashes, portable archive initial state and license presence in archives.
Does not execute binaries or certify third-party licensing compliance.
"""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import tarfile
import zipfile


def expected(version):
    base=f'LibreGED-NG-{version}'
    return [f'libreged-ng_{version}_amd64.deb',f'{base}-x86_64.AppImage',
            f'{base}-linux-x86_64-portable.tar.gz',f'{base}-windows-x64-setup.exe',
            f'{base}-windows-x64-portable.zip',f'{base}-windows-x64-server.zip',
            *[f'{base}-macos-{arch}{suffix}' for arch in ('x86_64','arm64') for suffix in ('.dmg','-portable.zip')]]


def validate_portable(entries):
    # No extraction and no modification of the user's test directory.
    root='LibreGED-NG-Portable'
    paths={str(PurePosixPath(name)) for name in entries}
    for leaf in ('LICENSE','THIRD_PARTY_NOTICES.md','LibreGED.portable','Data','Documents','Sauvegardes'):
        if f'{root}/{leaf}' not in paths: raise ValueError(f'Missing portable entry: {leaf}')
    for leaf in ('Data','Documents','Sauvegardes'):
        if any(name.startswith(f'{root}/{leaf}/') for name in paths):
            raise ValueError(f'Portable archive contains non-empty {leaf}')


def verify(directory, version='1.0.0'):
    for name in expected(version):
        candidates=[p for p in directory.rglob(name) if p.is_file()]
        # An extracted portable tree can contain a duplicate AppImage; only use
        # original artifacts with their adjacent checksum files.
        candidates=[p for p in candidates if p.with_name(name+'.sha256').is_file()]
        if len(candidates)!=1: raise ValueError(f'Expected exactly one original with checksum: {name}')
        p=candidates[0]
        checksum=p.with_name(name+'.sha256').read_text(encoding='ascii').strip().split(maxsplit=1)
        if len(checksum)!=2 or checksum[1].lstrip('*')!=name: raise ValueError(f'Invalid checksum file: {name}')
        with p.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=checksum[0].lower(): raise ValueError(f'SHA256 mismatch: {name}')
        if name.endswith('-portable.tar.gz'):
            with tarfile.open(p,'r:gz') as archive:validate_portable(archive.getnames())
        if name.endswith('.zip'):
            with zipfile.ZipFile(p) as archive:
                entries=archive.namelist()
                if name.endswith('-portable.zip'):validate_portable(entries)
                else:
                    for leaf in ('LICENSE','THIRD_PARTY_NOTICES.md','legal/build-inventory.json'):
                        if '_internal/'+leaf not in entries: raise ValueError(f'Server archive missing {leaf}')
        print(f'OK {name} ({p.stat().st_size:,} bytes)')
    print('PASS: 10 original release packages; SHA256; portable initial state; archive notices.')
    print('Not a security audit or third-party licensing approval.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path);parser.add_argument('--version',default='1.0.0')
    args=parser.parse_args()
    try:verify(args.directory.resolve(),args.version)
    except (OSError,ValueError,tarfile.TarError,zipfile.BadZipFile) as exc:parser.exit(1,f'ERROR: {exc}\n')
