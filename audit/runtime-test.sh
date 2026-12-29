#!/usr/bin/env bash
set -euo pipefail
root="$PWD"
app=$(find "$root/input" -type f -name 'LibreGED-NG-1.0.1-x86_64.AppImage' -print -quit)
test -n "$app"
chmod +x "$app"
mkdir -p evidence/runtime
cd audit/runtime
printf '%s' 'https://github.com/AppImage/type2-runtime/commit/fedfad5' > src/runtime/version
# Modify an existing error string in libfuse, not application code.
python3 - <<'PY'
from pathlib import Path
p=Path('patches/libfuse/mount.c.diff')
s=p.read_text(); old='Error: $%s not set'; assert s.count(old)==1
p.write_text(s.replace(old, 'LIBREGED_FUSE_RELINK_TEST: $%s not set'))
PY
# Avoid creating a device inside the Docker build: a regular placeholder is enough for the install script's existence check.
sed -i '/^RUN bash scripts\/common\/install-dependencies.sh/i RUN touch /dev/fuse' scripts/docker/Dockerfile
docker build -t libreged-runtime-audit -f scripts/docker/Dockerfile .
docker run --rm libreged-runtime-audit sh -c 'cat /etc/alpine-release; apk info -v | sort' > "$root/evidence/runtime/packages-actual.txt"
docker run --rm -v "$PWD:/ws" -w /ws libreged-runtime-audit bash scripts/build-runtime.sh
runtime="$PWD/out/runtime-x86_64"
strings "$runtime" > "$root/evidence/runtime/strings.txt"
grep -F 'LIBREGED_FUSE_RELINK_TEST' "$root/evidence/runtime/strings.txt"
rm "$root/evidence/runtime/strings.txt"
cp "$runtime" "$root/evidence/runtime/"
cp patches/libfuse/mount.c.diff "$root/evidence/runtime/modified-mount.c.diff"
cd "$root"
offset=$("$app" --appimage-offset)
python3 - "$app" "$runtime" "$offset" <<'PY'
import sys, shutil
from pathlib import Path
app,runtime,offset=sys.argv[1:]; offset=int(offset)
with open(app,'rb') as f, open('modified.AppImage','wb') as o:
    f.seek(offset); assert f.read(4)==b'hsqs'; f.seek(offset)
    o.write(Path(runtime).read_bytes()); shutil.copyfileobj(f,o)
PY
chmod +x modified.AppImage
[[ $(./modified.AppImage --appimage-offset) == $(stat -c %s "$runtime") ]]
./modified.AppImage --appimage-extract > /dev/null
./squashfs-root/AppRun --self-check | tee evidence/runtime/self-check.json
python3 - <<'PY'
import json
from pathlib import Path
r=json.loads(Path('evidence/runtime/self-check.json').read_text()); assert r['version']=='1.0.1' and r['frozen'] and r['crypto'] and r['resources']
PY
printf '%s\n' 'Modified libfuse marker present; rebuilt runtime extracts original payload and application self-check passes. Not a byte-identical build or a FUSE mount test.' > evidence/runtime/result.txt
