#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PYTHON="$(command -v python3 || true)"
if [[ -z "$PYTHON" ]]; then echo "Python 3 est nécessaire." >&2; exit 1; fi
exec "$PYTHON" server.py "$@"
