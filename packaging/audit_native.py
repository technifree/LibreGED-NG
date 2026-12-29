#!/usr/bin/env python3
"""Collect build provenance from PyInstaller Analysis TOCs (no binaries executed).
Evidence only; missing provenance is reported rather than silently approved.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def run(*args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=20)
        return p.stdout.strip() if p.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        return ''


def entries(obj):
    if isinstance(obj, (tuple, list)):
        if len(obj) == 3 and all(isinstance(x, str) for x in obj) and obj[2] in {'BINARY','EXTENSION','DATA','SYMLINK'}:
            yield tuple(obj)
        else:
            for item in obj:
                yield from entries(item)


def collect(build, out):
    out.mkdir(parents=True, exist_ok=True)
    tocs = sorted(build.rglob('Analysis-*.toc'))
    if not tocs:
        raise ValueError('No PyInstaller Analysis TOC found')
    result = []
    packages = {}
    for toc in tocs:
        for dest, origin, kind in sorted(set(entries(ast.literal_eval(toc.read_text(encoding='utf-8'))))):
            if kind not in {'BINARY','EXTENSION'}:
                continue
            source = Path(origin)
            row = {'destination':dest,'kind':kind,'origin':origin,'toc':str(toc.relative_to(build))}
            if source.is_file():
                with source.open('rb') as f:
                    row['source_sha256'] = hashlib.file_digest(f,'sha256').hexdigest()
            if sys.platform.startswith('linux') and source.is_file():
                found = ''
                for candidate in dict.fromkeys((str(source),str(source.resolve()),str(source).removeprefix('/usr'))):
                    if candidate.startswith('/'):
                        found = run('dpkg-query','-S',candidate)
                        if found: break
                if found and ': ' in found:
                    pkg = found.splitlines()[0].split(': ',1)[0]
                    if ',' not in pkg:
                        row['package'] = pkg
                        if pkg not in packages:
                            info = run('dpkg-query','-W','-f=${Package}\t${Version}\t${source:Package}\t${source:Version}',pkg)
                            fields = info.split('\t')
                            packages[pkg] = dict(zip(('name','version','source','source_version'),fields))
                            for name in dict.fromkeys((pkg,pkg.split(':')[0])):
                                copyright = Path('/usr/share/doc')/name/'copyright'
                                if copyright.is_file():
                                    destfile = out/'debian-copyright'/pkg.replace(':','_')/'copyright'
                                    destfile.parent.mkdir(parents=True,exist_ok=True)
                                    shutil.copyfile(copyright,destfile)
                                    packages[pkg]['copyright'] = str(destfile.relative_to(out))
                                    break
            row['review'] = 'manual review required'
            result.append(row)
    (out/'native-provenance.json').write_text(json.dumps({'platform':sys.platform,'entries':result,'debian_packages':packages},indent=2),encoding='utf-8')
    print(f'{len(result)} native entries, {len(packages)} Debian package origins; evidence only')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',type=Path,default=Path('build'))
    p.add_argument('--out',type=Path,default=Path('build/legal/native'))
    a=p.parse_args(); collect(a.build,a.out)
