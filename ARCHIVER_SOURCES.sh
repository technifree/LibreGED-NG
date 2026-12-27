#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VERSION="$(sed -n "s/^APP_VERSION=['\"]\\([0-9A-Za-z.-]*\\)['\"].*/\\1/p" "$ROOT/server.py" | head -n 1)"
if [[ -z "$VERSION" ]]; then
  echo "Impossible de déterminer la version dans server.py." >&2
  exit 1
fi

DOWNLOAD_DIR="$(xdg-user-dir DOWNLOAD 2>/dev/null || true)"
[[ -n "$DOWNLOAD_DIR" && -d "$DOWNLOAD_DIR" ]] || DOWNLOAD_DIR="$HOME"
OUTPUT="$DOWNLOAD_DIR/LibreGED_NG_v${VERSION}_sources.tar.gz"

cd "$ROOT"
tar -czf "$OUTPUT" \
  --exclude='./.git' --exclude='./.git/**' --exclude='./.pytest_cache' \
  --exclude='./build' --exclude='./dist' --exclude='./.venv-build' \
  --exclude='./data' --exclude='./data/**' \
  --exclude='./data.sauvegarde-*' --exclude='./data.sauvegarde-*/**' \
  --exclude='./Documents' --exclude='./Documents/**' \
  --exclude='./Backups' --exclude='./Backups/**' \
  --exclude='*/__pycache__' --exclude='**/__pycache__' \
  --exclude='*.pyc' --exclude='*.pyo' \
  --exclude='*.log' --exclude='*.sqlite' --exclude='*.sqlite3' --exclude='*.db' \
  --exclude='.env' --exclude='*.key' --exclude='*.pem' \
  --exclude='profile.json' --exclude='.instance.lock' --exclude='*.sqlite3-*' \
  --exclude='active-library.json' --exclude='.active-library-*' --exclude='backup-settings.json' --exclude='*.lgbak' --exclude='LibreGED-*.zip' --exclude='.libreged-*' --exclude='.recovery-import-*' \
  .

if tar -tzf "$OUTPUT" | grep -E '(^|/)(data|Documents|Backups)(/|$)|\.sqlite3?($|-)|(^|/)profile\.json$|(^|/)\.instance\.lock$|\.log$|\.py[co]$|\.key$|\.pem$|(^|/)\.env$|(^|/)active-library\.json$|(^|/)\.active-library-|(^|/)backup-settings\.json$|\.lgbak$|(^|/)LibreGED-.*\.zip$|(^|/)\.libreged-|(^|/)\.recovery-import-' >/dev/null; then
  rm -f "$OUTPUT"
  echo "Archive refusée : un fichier d'état ou sensible a été détecté." >&2
  exit 1
fi

echo "Archive de sources créée : $OUTPUT"
ls -lh "$OUTPUT"
