"""Reject unused GNU Readline components in Linux bundles."""
from pathlib import Path


def verify(bundle):
    unwanted = [
        str(p.relative_to(bundle))
        for p in Path(bundle).rglob('*')
        if p.is_file() and (
            p.name.startswith('libreadline.so')
            or p.name.startswith('readline.cpython-')
            or p.name == 'readline.so'
        )
    ]
    if unwanted:
        raise RuntimeError(
            'Unexpected GNU Readline components: '
            + ', '.join(unwanted)
        )
