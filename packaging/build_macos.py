#!/usr/bin/env python3
"""Build native macOS DMG + portable ZIP from a smoke-tested .app bundle.
Test distribution: ad-hoc code signature, not Developer ID notarized.
"""
import argparse
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from build_portable import VERSION, ROOT, init_folder, publish


def run(*args, **kw):
    return subprocess.run([str(x) for x in args],check=True,**kw)


def build(app,output):
    arch=platform.machine()
    if sys.platform!='darwin' or arch not in ('arm64','x86_64'):
        raise ValueError('Native macOS arm64 or x86_64 build required')
    binary=app/'Contents/MacOS/LibreGED-NG'
    if not binary.is_file(): raise ValueError('Run packaging/build.py first')
    report=json.loads((ROOT/'dist/macos-build-report.json').read_text(encoding='utf-8'))
    info=json.loads(subprocess.check_output([str(binary),'--self-check'],text=True,timeout=60))
    if report.get('smoke')!='passed' or report.get('machine')!=arch or report.get('bundle')!=info or info.get('version')!=VERSION or not all(info.get(k) is True for k in ('frozen','resources','crypto')):
        raise ValueError('macOS bundle smoke/version mismatch')
    if subprocess.check_output(['lipo','-archs',str(binary)],text=True).strip().split()!=[arch]:
        raise ValueError('Wrong macOS executable architecture')
    run('codesign','--verify','--deep','--strict',app)
    portable_source=app.with_name('LibreGED NG Portable.app')
    if not portable_source.is_dir():raise ValueError('Portable .app missing: rebuild both bundles')
    run('codesign','--verify','--deep','--strict',portable_source)
    portable_binary=portable_source/'Contents/MacOS/LibreGED-NG'
    if json.loads(subprocess.check_output([str(portable_binary),'--self-check'],text=True,timeout=60))!=info:
        raise ValueError('Portable macOS executable self-check mismatch')
    output.mkdir(parents=True,exist_ok=True)
    basename=f'LibreGED-NG-{VERSION}-macos-{arch}'
    with tempfile.TemporaryDirectory(prefix='.macos-',dir=output) as temp:
        temp=Path(temp); stage=temp/'desktop';stage.mkdir()
        run('ditto',app,stage/'LibreGED NG.app');(stage/'Applications').symlink_to('/Applications')
        for name in ('LICENSE','THIRD_PARTY_NOTICES.md'):
            shutil.copyfile(ROOT/name,stage/name)
        dmg=temp/(basename+'.dmg')
        run('hdiutil','create','-volname','LibreGED NG','-srcfolder',stage,'-format','UDZO','-ov',dmg)
        run('hdiutil','verify',dmg)
        portable=temp/'LibreGED-NG-Portable';init_folder(portable)
        portable_app=portable/'LibreGED NG Portable.app'
        run('ditto',portable_source,portable_app);run('codesign','--verify','--deep','--strict',portable_app)
        archive=temp/(basename+'-portable.zip')
        run('ditto','-c','-k','--sequesterRsrc','--keepParent',portable,archive)
        # Preserve .app symlinks and executable modes, unlike ordinary ZIP extraction.
        extracted=temp/'verify';extracted.mkdir();run('ditto','-x','-k',archive,extracted)
        run('codesign','--verify','--deep','--strict',extracted/portable.name/portable_app.name)
        return [publish(dmg,output),publish(archive,output)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--app',type=Path,default=ROOT/'dist/LibreGED NG.app')
    p.add_argument('--output',type=Path,default=ROOT/'dist/macos-packages')
    args=p.parse_args()
    try:
        for path in build(args.app.resolve(),args.output.resolve()):print('Package:',path)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc: p.exit(1,f'LibreGED NG: {exc}\n')

if __name__=='__main__':main()
