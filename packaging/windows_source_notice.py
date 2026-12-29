"""Embed matching upstream source and exact installed Python source for Pystray."""
import hashlib
from importlib import metadata
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile

ROOT = Path(__file__).resolve().parent


def compare_and_copy(archive, installed, target):
    target = Path(target)
    installed = Path(installed)
    upstream = {}
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar.getmembers():
            parts = PurePosixPath(member.name).parts
            if member.isfile() and parts[:3] == ('pystray-0.19.5', 'lib', 'pystray') and member.name.endswith('.py'):
                relative = PurePosixPath(*parts[3:])
                if '..' in relative.parts or relative.is_absolute():
                    raise ValueError('Unsafe source path')
                upstream[relative.as_posix()] = tar.extractfile(member).read()
    actual = {p.relative_to(installed).as_posix(): p.read_bytes() for p in installed.rglob('*.py')}
    if not upstream or not actual:
        raise ValueError('Missing Pystray source')
    def normalized(data):
        return data.replace(b'\r\n', b'\n')
    if set(upstream) != set(actual) or any(normalized(upstream[k]) != normalized(actual[k]) for k in actual):
        raise ValueError('Installed Pystray source differs from upstream archive; inspect before public build')
    for name, data in actual.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return len(actual)


def collect(legal):
    dist = metadata.distribution('pystray')
    if dist.version != '0.19.5':
        raise ValueError('Unexpected Pystray version')
    source = ROOT / 'third_party/pystray'
    archive = source / 'pystray_0.19.5.orig.tar.gz'
    origin = json.loads((source/'source-origin.json').read_text(encoding='utf-8'))
    if hashlib.sha256(archive.read_bytes()).hexdigest() != origin['sha256']:
        raise ValueError('Pystray source checksum mismatch')
    out = Path(legal)/'lgpl-source'
    out.mkdir(parents=True, exist_ok=True)
    count = compare_and_copy(archive, dist.locate_file('pystray'), out/'installed-pystray')
    for p in source.iterdir():
        if p.is_file(): shutil.copyfile(p, out/p.name)
    origin.update({'python_source_files_matched': count, 'correspondence_verified': True,
                   'verification_scope': 'installed Pystray .py files, normalized line endings; not a binary reproducibility claim'})
    (out/'source-origin.json').write_text(json.dumps(origin, indent=2), encoding='utf-8')
