"""Collect available notices and installed build dependency versions; not an audited SBOM."""
from importlib import metadata
from pathlib import Path
import json
import re
import shutil
import sys


def collect(target):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    inventory = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata.get('Name') or '').lower()):
        name = dist.metadata.get('Name') or 'unknown'
        safe = re.sub(r'[^A-Za-z0-9._-]', '_', name + '-' + dist.version).strip('.') or 'unknown'
        folder = target / safe
        folder.mkdir(exist_ok=True)
        raw = dist.read_text('METADATA')
        if raw:
            (folder/'METADATA.txt').write_text(raw, encoding='utf-8')
        for i, f in enumerate(dist.files or []):
            parts = [part.lower() for part in f.parts]
            if not parts[-1].startswith(('license','licence','copying','notice','copyright','authors')) and parts[-1] != 'license.terms':
                continue
            source = Path(dist.locate_file(f))
            if source.is_file():
                shutil.copyfile(source, folder / (str(i) + '-' + source.name))
        inventory.append({'name':name,'version':dist.version,'license_expression':dist.metadata.get('License-Expression')})
    for base in (Path(sys.base_prefix), Path(sys.base_prefix)/'lib'):
        for name in ('LICENSE.txt','LICENSE','LICENSE.Python'):
            source = base/name
            if source.is_file():
                shutil.copyfile(source,target/('Python-'+name))
    (target/'build-inventory.json').write_text(json.dumps({'python':sys.version,'distributions':inventory},indent=2),encoding='utf-8')
