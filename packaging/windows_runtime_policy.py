"""Windows 10+ uses system UCRT and the Microsoft VC v14 x64 prerequisite."""
from pathlib import Path, PureWindowsPath


def system_runtime(name):
    leaf = PureWindowsPath(str(name)).name.lower()
    return (leaf == 'ucrtbase.dll' or
            (leaf.startswith(('api-ms-win-', 'ext-ms-win-', 'vcruntime140', 'msvcp140', 'concrt140', 'vcomp140')) and leaf.endswith('.dll')))


def filter_binaries(entries):
    return [entry for entry in entries if not system_runtime(entry[0])]


def verify(bundle):
    unwanted = [str(p.relative_to(bundle)) for p in Path(bundle).rglob('*')
                if p.is_file() and system_runtime(p.name)]
    if unwanted:
        raise RuntimeError('Unexpected app-local Microsoft runtime: ' + ', '.join(unwanted))
