"""Collect extra Linux distribution notices before the bundle is frozen."""
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen
from importlib.metadata import distribution


def collect(legal):
    legal = Path(legal)
    common = legal / 'common-licenses'
    common.mkdir(parents=True, exist_ok=True)
    for name in ('GPL-2', 'GPL-3', 'LGPL-2', 'LGPL-2.1', 'LGPL-3'):
        shutil.copyfile(Path('/usr/share/common-licenses') / name, common / name)
    ver = '.'.join(map(str, sys.version_info[:3]))
    target = legal / ('cpython-' + ver) / 'LICENSE'
    target.parent.mkdir(parents=True, exist_ok=True)
    local = Path(sys.base_prefix) / 'LICENSE'
    if local.is_file():
        shutil.copyfile(local, target)
    else:
        url = f'https://raw.githubusercontent.com/python/cpython/v{ver}/LICENSE'
        with urlopen(url, timeout=30) as response:
            data = response.read()
        if b'PYTHON SOFTWARE FOUNDATION' not in data:
            raise RuntimeError('Unexpected CPython license content')
        target.write_bytes(data)
    (legal / 'ADDITIONAL-CREDITS.md').write_text(
        'LibreGED NG uses software based in part on the work of the FreeType Team.\n'
        'https://www.freetype.org/\n\n'
        'This software is based in part on the work of the Independent JPEG Group.\n\n'
        'Linux host prerequisites: libstdc++6 and libgcc-s1 (GCC 12 or compatible newer).\n'
        'The application is MIT; third-party components keep their licenses.\n', encoding='utf-8')
    # Preserve any installed wheel SBOMs and supplemental notices as evidence.
    dist = distribution('cryptography')
    for item in dist.files or ():
        path = Path(str(item))
        if any(part.endswith('.dist-info') for part in path.parts) and (
            'sboms' in path.parts or path.name.upper().startswith(('NOTICE', 'LICENSE', 'COPYING'))
        ):
            original = Path(dist.locate_file(item))
            if original.is_file():
                dest = legal / 'cryptography-wheel-evidence' / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, dest)
