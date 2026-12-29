"""Verify the embedded runtime against the already reviewed upstream bytes."""
import re
import subprocess
import sys
from pathlib import Path


def verify(runtime, image):
    expected = bytearray(Path(runtime).read_bytes())
    with Path(image).open('rb') as f:
        actual = bytearray(f.read(len(expected)))
    if len(actual) != len(expected):
        raise RuntimeError('Truncated AppImage runtime')
    sections = subprocess.check_output(['readelf', '-SW', str(runtime)], text=True)
    for line in sections.splitlines():
        # ELF section table: index, name, type, address, offset, size, ...
        m = re.match(r'^\s*\[\s*\d+\]\s+(\.digest_md5|\.upd_info)\s+\S+\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)', line)
        if m:
            start, size = (int(x, 16) for x in m.groups()[1:])
            if start + size > len(expected):
                raise RuntimeError('Invalid mutable section')
            expected[start:start+size] = bytes(size)
            actual[start:start+size] = bytes(size)
    if actual != expected:
        raise RuntimeError('AppImage runtime differs from reviewed upstream runtime')
    print('AppImage runtime verified (excluding mutable digest/update sections)')


if __name__ == '__main__':
    verify(*sys.argv[1:])
