"""Reject unused GNU Readline components in Linux bundles."""
from pathlib import Path


def is_host_runtime(name):
    return (name == 'libgcc_s.so' or name.startswith('libgcc_s.so.')
            or name == 'libstdc++.so' or name.startswith('libstdc++.so.'))


def remove_host_runtimes(bundle):
    """Remove only GCC shared libraries provided by the supported host."""
    for p in Path(bundle).rglob('*'):
        if is_host_runtime(p.name) and (p.is_file() or p.is_symlink()):
            print(f'Host runtime: removing {p.relative_to(bundle)}')
            p.unlink()
    # PyInstaller can create aliases with other names; fail rather than ship
    # a broken symlink or silently delete an unrelated file.
    for p in Path(bundle).rglob('*'):
        if p.is_symlink() and not p.exists():
            raise RuntimeError(f'Broken bundle symlink: {p}')



def verify(bundle):
    unwanted = [
        str(p.relative_to(bundle))
        for p in Path(bundle).rglob('*')
        if (p.is_file() or p.is_symlink()) and (
            p.name.startswith('libreadline.so')
            or p.name.startswith('readline.cpython-')
            or p.name == 'readline.so'
            or is_host_runtime(p.name)
        )
    ]
    if unwanted:
        raise RuntimeError(
            'Unexpected GNU Readline components or bundled GCC runtime: '
            + ', '.join(unwanted)
        )
