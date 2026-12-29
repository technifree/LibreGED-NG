#!/usr/bin/env python3
"""Package an already validated native Windows bundle or Linux AppImage."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from portable_mode import MARKER, CONTENT
VERSION=re.search(r"^APP_VERSION=['\"]([^'\"]+)",(ROOT/'server.py').read_text(encoding='utf-8'),re.M).group(1)


def init_folder(folder):
    folder.mkdir(exist_ok=True)
    (folder/MARKER).write_text(CONTENT,encoding='ascii',newline='\n')
    for name in ('Data','Documents','Sauvegardes'):
        (folder/name).mkdir()
    shutil.copyfile(ROOT/'PORTABLE.md',folder/'LISEZMOI-PORTABLE.md')
    for name in ('LICENSE','THIRD_PARTY_NOTICES.md'):
        shutil.copyfile(ROOT/name,folder/name)


def publish(candidate, output):
    with candidate.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
    target=output/candidate.name
    checksum=candidate.with_name(candidate.name+'.sha256')
    checksum.write_text(f'{digest}  {candidate.name}\n',encoding='ascii')
    os.replace(candidate,target); os.replace(checksum,output/checksum.name)
    return target


def windows_archive(bundle, output):
    from build_windows import validate_bundle
    validate_bundle(bundle)
    expected={'LibreGED-NG.exe','LibreGED.exe','_internal','build-report.json'}
    if {p.name for p in bundle.iterdir()} != expected:
        raise ValueError('Unexpected files in the frozen bundle; rebuild in a clean dist folder')
    output.mkdir(parents=True,exist_ok=True)
    name=f'LibreGED-NG-{VERSION}-windows-x64-portable.zip'
    with tempfile.TemporaryDirectory(prefix='.portable-',dir=output) as temp:
        temp=Path(temp); folder=temp/'LibreGED-NG-Portable'
        shutil.copytree(bundle,folder)
        init_folder(folder)
        candidate=temp/name
        with zipfile.ZipFile(candidate,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for path in sorted(folder.rglob('*')):
                z.write(path,path.relative_to(temp).as_posix())
        with zipfile.ZipFile(candidate) as z:
            if z.testzip(): raise RuntimeError('Portable ZIP verification failed')
        return publish(candidate,output)


def linux_archive(appimage,output):
    if not appimage.is_file() or not os.access(appimage,os.X_OK): raise ValueError('AppImage executable required')
    data=json.loads(subprocess.check_output([str(appimage),'--appimage-extract-and-run','--self-check'],text=True,timeout=60))
    if data.get('version')!=VERSION or not all(data.get(k) is True for k in ('frozen','crypto','resources')):
        raise ValueError('AppImage self-check or version mismatch')
    output.mkdir(parents=True,exist_ok=True)
    name=f'LibreGED-NG-{VERSION}-linux-{platform.machine()}-portable.tar.gz'
    with tempfile.TemporaryDirectory(prefix='.portable-',dir=output) as temp:
        temp=Path(temp);folder=temp/'LibreGED-NG-Portable';init_folder(folder)
        target=folder/appimage.name;shutil.copy2(appimage,target);target.chmod(0o755)
        candidate=temp/name
        with tarfile.open(candidate,'w:gz') as archive: archive.add(folder,arcname=folder.name)
        with tarfile.open(candidate,'r:gz') as archive:
            if not any(member.name.endswith('/'+MARKER) for member in archive):raise RuntimeError('Missing portable marker')
        return publish(candidate,output)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,default=ROOT/'dist/LibreGED-NG')
    p.add_argument('--appimage',type=Path)
    p.add_argument('--output',type=Path,default=ROOT/'dist/portable-packages')
    args=p.parse_args()
    try:
        if sys.platform=='win32': result=windows_archive(args.bundle.resolve(),args.output.resolve())
        elif sys.platform=='linux' and args.appimage: result=linux_archive(args.appimage.resolve(),args.output.resolve())
        else: raise ValueError('Use native Windows bundle or --appimage on Linux; macOS: build_macos.py')
        print('Package:',result)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc: p.exit(1,f'LibreGED NG: {exc}\n')

if __name__=='__main__':main()
