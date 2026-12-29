#!/usr/bin/env python3
"""Build Linux packages from a validated native PyInstaller onedir bundle."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = 'libreged-ng'
VERSION = re.search(r"^APP_VERSION=['\"]([^'\"]+)", (ROOT/'server.py').read_text(), re.M).group(1)
ARCHES = {'x86_64': ('amd64', 'x86_64'), 'aarch64': ('arm64', 'aarch64')}


def write(path, content, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    path.chmod(0o755 if executable else 0o644)


def desktop(recovery=False, appimage=False):
    name = 'LibreGED NG: Recovery' if recovery else 'LibreGED NG'
    fr = 'LibreGED NG : Récupération' if recovery else 'LibreGED NG'
    exe = 'libreged-ng --recovery' if recovery else 'libreged-ng'
    return f'''[Desktop Entry]
Type=Application
Name={name}
Name[fr]={fr}
Comment={'Restore a library' if recovery else 'Electronic document management'}
Comment[fr]={'Restaurer une bibliothèque' if recovery else 'Gestion électronique de documents'}
Exec={exe}
Icon=libreged-ng
Terminal=false
Categories=Office;
StartupNotify=false
''' + (('Actions=Controls;Recovery;\n' if appimage else 'Actions=Controls;\n') + '''
[Desktop Action Controls]
Name=LibreGED controls
Name[fr]=Commandes LibreGED
Exec=libreged-ng --desktop --no-tray
''' + ('''
[Desktop Action Recovery]
Name=Recovery
Name[fr]=Récupération
Exec=libreged-ng --recovery
''' if appimage else '') if not recovery else '')


def validate_bundle(bundle, arch):
    binary = bundle/'LibreGED-NG'
    if not binary.is_file() or not (bundle/'_internal').is_dir():
        raise ValueError('Native onedir bundle missing; run packaging/build.py first.')
    for path in bundle.rglob('*'):
        if path.is_symlink() and (os.path.isabs(os.readlink(path)) or not path.resolve().is_relative_to(bundle) or not path.exists()):
            raise ValueError(f'Unsafe or broken bundle link: {path}')
    report = json.loads((bundle/'build-report.json').read_text())
    if report.get('smoke') != 'passed' or report.get('machine') != arch:
        raise ValueError('Native smoke test or architecture mismatch')
    data = json.loads(subprocess.check_output([str(binary), '--self-check'], text=True, timeout=30))
    if data != report.get('bundle') or data.get('version') != VERSION or not all(data.get(k) is True for k in ('frozen','crypto','resources')):
        raise ValueError('Bundle version/self-check mismatch; rebuild the bundle.')
    return report


def stage(root, bundle, appimage=False):
    base = root/('usr/lib/libreged-ng' if appimage else 'opt/libreged-ng')
    shutil.copytree(bundle, base, symlinks=True)
    if appimage:
        launcher = '''#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ "$#" -eq 0 ]; then set -- --desktop; fi
exec "$HERE/lib/libreged-ng/LibreGED-NG" "$@"
'''
    else:
        launcher = '''#!/bin/sh
set -eu
if [ "$#" -eq 0 ]; then set -- --desktop; fi
exec /opt/libreged-ng/LibreGED-NG "$@"
'''
    write(root/'usr/bin/libreged-ng', launcher, True)
    write(root/'usr/share/applications/libreged-ng.desktop', desktop(appimage=appimage))
    if not appimage:
        write(root/'usr/share/applications/libreged-ng-recovery.desktop', desktop(True))
        write(root/'usr/bin/libreged-server', '#!/bin/sh\nexec /opt/libreged-ng/LibreGED-NG --server-config "$@"\n', True)
    icon = root/'usr/share/icons/hicolor/512x512/apps/libreged-ng.png'
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT/'web/assets/pwa-512.png', icon)
    docs = root/'usr/share/doc/libreged-ng'
    docs.mkdir(parents=True, exist_ok=True)
    for name in ('LICENSE','THIRD_PARTY_NOTICES.md','GUIDE_UTILISATEUR.md','USER_GUIDE.md','README_EN.md','README.md','LISEZMOI.md','DISTRIBUTION.md','GUIDE_SAUVEGARDE.md','GUIDE_SAUVEGARDE_EN.md','GUIDE_RESEAU.md','GUIDE_COMPANION.md','SERVER.md','SERVER_EN.md'):
        shutil.copyfile(ROOT/name, docs/name)
    if appimage:
        write(root/'AppRun', '''#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$HERE/usr/bin/libreged-ng" "$@"
''', True)
        shutil.copyfile(icon, root/'libreged-ng.png')
        shutil.copyfile(root/'usr/share/applications/libreged-ng.desktop', root/'libreged-ng.desktop')
        (root/'.DirIcon').symlink_to('libreged-ng.png')


def build_deb(bundle, output, arch, glibc):
    if not re.fullmatch(r'\d+\.\d+', glibc): raise ValueError('Unknown glibc baseline')
    version = VERSION.replace('-', '~', 1)
    with tempfile.TemporaryDirectory(prefix='libreged-deb-') as name:
        root = Path(name)/'package'; root.mkdir()
        stage(root, bundle)
        # Conservative host baseline; X11 libraries needed by bundled Tcl/Tk.
        deps = f'libc6 (>= {glibc}), xdg-utils, libx11-6, libxext6, libxft2, libxrender1, libfontconfig1, libfreetype6, libxss1, libstdc++6 (>= 12), libgcc-s1 (>= 12), zlib1g'
        size = sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and not p.is_symlink()) // 1024 + 1
        write(root/'DEBIAN/control', f'''Package: libreged-ng
Version: {version}
Architecture: {arch}
Maintainer: LibreGED NG Project
Section: office
Priority: optional
Installed-Size: {size}
Depends: {deps}
Suggests: libreoffice
Description: Gestion électronique de documents
 LibreGED NG is a local and private-network document management application.
 Includes the Python runtime, Companion and graphical recovery assistant.
''')
        # No maintainer scripts: dpkg only owns application files, never user data.
        target = output/f'libreged-ng_{version}_{arch}.deb'
        with tempfile.TemporaryDirectory(prefix='.deb-', dir=output) as build_name:
            temporary = Path(build_name)/target.name
            subprocess.run(['dpkg-deb','--root-owner-group','--build',str(root),str(temporary)],check=True)
            subprocess.run(['dpkg-deb','--info',str(temporary)],check=True)
            temporary.replace(target)
        return target


def build_appdir(bundle, output):
    target = output/'LibreGED-NG.AppDir'
    # Never recursively delete an existing directory supplied by a developer.
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'{target} already exists; choose a fresh --output directory.')
    with tempfile.TemporaryDirectory(prefix='.appdir-',dir=output) as name:
        root = Path(name)/'LibreGED-NG.AppDir';root.mkdir()
        stage(root,bundle,True)
        root.rename(target)
    return target


def build_appimage(appdir, output, arch, tool):
    target = output/f'LibreGED-NG-{VERSION}-{arch}.AppImage'
    with tempfile.TemporaryDirectory(prefix='.image-', dir=output) as name:
        temp = Path(name)/target.name
        runtime = os.environ.get('APPIMAGETOOL_RUNTIME_FILE')
        runtime_args = ['--runtime-file', runtime] if runtime else []
        subprocess.run([str(tool), '--no-appstream', *runtime_args, str(appdir), str(temp)], check=True,
                       env=dict(os.environ, ARCH=arch, APPIMAGE_EXTRACT_AND_RUN='1'))
        if not temp.is_file(): raise RuntimeError('appimagetool did not produce an image')
        temp.chmod(0o755)
        check = json.loads(subprocess.check_output([str(temp),'--appimage-extract-and-run','--self-check'],text=True,timeout=60))
        if check.get('version') != VERSION or not all(check.get(k) is True for k in ('frozen','crypto','resources')):
            raise RuntimeError('AppImage self-check failed')
        temp.replace(target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('deb','appdir','appimage','all'), default='deb')
    parser.add_argument('--bundle', type=Path, default=ROOT/'dist/LibreGED-NG')
    parser.add_argument('--output', type=Path, default=ROOT/'dist/linux-packages')
    parser.add_argument('--appimagetool', type=Path)
    args = parser.parse_args()
    if sys.platform != 'linux' or platform.machine() not in ARCHES: parser.error('Linux x86_64 or aarch64 required')
    arch, app_arch = ARCHES[platform.machine()]
    bundle=args.bundle.resolve(); output=args.output.resolve()
    if output.is_relative_to(bundle) or bundle.is_relative_to(output): parser.error('Output and bundle must be separate directories')
    tool = args.appimagetool or shutil.which('appimagetool')
    if args.format in ('all','appimage'):
        if not tool: parser.error('appimagetool absent / missing; specify --appimagetool PATH.')
        tool = Path(tool).resolve()
        if not tool.is_file(): parser.error(f'appimagetool introuvable / not found: {tool}')
        if not os.access(tool, os.X_OK): parser.error(f'appimagetool non exécutable / not executable: {tool}')
    validate_bundle(bundle, platform.machine())
    output.mkdir(parents=True,exist_ok=True)
    files=[]
    if args.format in ('deb','all'):
        if not shutil.which('dpkg-deb'): parser.error('dpkg-deb required')
        files.append(build_deb(bundle,output,arch,platform.libc_ver()[1]))
    if args.format == 'appdir':
        print('AppDir:', build_appdir(bundle,output))
    if args.format in ('appimage','all'):
        # Private staging allows safe retries, preserving any existing AppDir.
        with tempfile.TemporaryDirectory(prefix='.appimage-stage-', dir=output) as name:
            appdir=build_appdir(bundle,Path(name))
            files.append(build_appimage(appdir,output,app_arch,tool))
    for path in files:
        with path.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        write(output/(path.name+'.sha256'),f'{digest}  {path.name}\n')
        print('Package:',path)
    return 0

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Construction impossible / Build failed: {exc}', file=sys.stderr)
        raise SystemExit(1)
