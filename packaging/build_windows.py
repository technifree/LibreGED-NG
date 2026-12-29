#!/usr/bin/env python3
"""Build the Windows x64 Inno Setup installer from a verified onedir bundle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.search(r"^APP_VERSION=['\"]([^'\"]+)", (ROOT/'server.py').read_text(encoding='utf-8'), re.M).group(1)


def pe_info(path):
    """Return machine and subsystem for a PE executable, rejecting invalid headers."""
    with Path(path).open('rb') as file:
        dos = file.read(64)
        if len(dos) != 64 or dos[:2] != b'MZ':
            raise ValueError(f'Not a Windows executable: {path}')
        file.seek(struct.unpack_from('<I', dos, 60)[0])
        header = file.read(24+70)
    if len(header) < 94 or header[:4] != b'PE\x00\x00' or struct.unpack_from('<H', header, 24)[0] != 0x20b:
        raise ValueError(f'Not a PE32+ executable: {path}')
    return struct.unpack_from('<H', header, 4)[0], struct.unpack_from('<H', header, 24+68)[0]


def validate_bundle(bundle):
    from windows_runtime_policy import verify
    verify(bundle)
    engine = bundle/'LibreGED-NG.exe'
    gui = bundle/'LibreGED.exe'
    if not (bundle/'_internal').is_dir() or not engine.is_file() or not gui.is_file():
        raise ValueError('Windows onedir bundle missing; run packaging/build.py first.')
    for path in bundle.rglob('*'):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f'Unexpected link in Windows bundle: {path}')
    if pe_info(engine) != (0x8664, 3) or pe_info(gui) != (0x8664, 2):
        raise ValueError('Expected x64 console engine and GUI launcher.')
    report = json.loads((bundle/'build-report.json').read_text(encoding='utf-8'))
    if (report.get('smoke') != 'passed' or report.get('win32_ipc_smoke') != 'passed'
            or report.get('machine','').lower() not in ('amd64','x86_64')):
        raise ValueError('Windows x64 smoke test report missing or invalid.')
    data = json.loads(subprocess.check_output([str(engine), '--self-check'], text=True, timeout=30))
    if data != report.get('bundle') or data.get('version') != VERSION or not all(data.get(k) is True for k in ('frozen','crypto','resources','win32_modules')):
        raise ValueError('Bundle version/self-check mismatch; rebuild the bundle.')
    return report


def find_iscc(explicit=None):
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file(): raise ValueError(f'ISCC.exe introuvable / not found: {path}')
        return path
    candidate = shutil.which('ISCC.exe')
    if candidate: return Path(candidate).resolve()
    for folder in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if not os.environ.get(folder): continue
        for relative in ('Inno Setup 6/ISCC.exe', 'Programs/Inno Setup 6/ISCC.exe'):
            candidate = Path(os.environ[folder])/relative
            if candidate.is_file(): return candidate
    raise ValueError('ISCC.exe introuvable. Installer Inno Setup 6 / Install Inno Setup 6.')


def build(bundle, output, tool):
    output.mkdir(parents=True, exist_ok=True)
    name = f'LibreGED-NG-{VERSION}-windows-x64-setup.exe'
    with tempfile.TemporaryDirectory(prefix='.inno-', dir=output) as temp:
        temp = Path(temp)
        subprocess.run([str(tool), f'/DAppVersion={VERSION}', f'/DBundleDir={bundle}',
                        f'/DPackageOutput={temp}', str(ROOT/'packaging/windows.iss')],
                       cwd=ROOT/'packaging', check=True)
        candidate = temp/name
        if not candidate.is_file() or candidate.stat().st_size == 0:
            raise RuntimeError('Inno Setup did not create an installer.')
        with candidate.open('rb') as file:
            digest = hashlib.file_digest(file, 'sha256').hexdigest()
        checksum = temp/(name+'.sha256')
        checksum.write_text(f'{digest}  {name}\n', encoding='ascii')
        os.replace(candidate, output/name)
        os.replace(checksum, output/checksum.name)
    return output/name


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle', type=Path, default=ROOT/'dist/LibreGED-NG')
    p.add_argument('--output', type=Path, default=ROOT/'dist/windows-packages')
    p.add_argument('--iscc', type=Path)
    args = p.parse_args()
    try:
        if sys.platform != 'win32' or platform.machine().lower() not in ('amd64','x86_64'):
            raise ValueError('Build on Windows x64, not through Wine or a Linux cross-build.')
        tool = find_iscc(args.iscc)
        validate_bundle(args.bundle.resolve())
        print('Package:', build(args.bundle.resolve(), args.output.resolve(), tool))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        p.exit(1, f'LibreGED NG: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
