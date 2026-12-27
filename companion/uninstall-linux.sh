#!/usr/bin/env bash
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
rm -f "$HOME/.local/bin/libreged-companion"
rm -f "$DATA_HOME/applications/libreged-companion.desktop" "$DATA_HOME/applications/libreged-companion-settings.desktop"
rm -rf "$HOME/.local/lib/libreged-companion"

python3 - <<'PY'
import os
from pathlib import Path
p=Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))/"mimeapps.list"
if p.exists():
    lines=p.read_text(encoding="utf-8",errors="replace").splitlines()
    kept=[line for line in lines if "x-scheme-handler/libreged=" not in line]
    if kept:
        p.write_text("\n".join(kept)+"\n",encoding="utf-8")
    else:
        p.unlink(missing_ok=True)
PY

echo "Programme et association libreged:// supprimés."
read -r -p "Supprimer aussi les serveurs approuvés et copies temporaires du compagnon ? [o/N] " answer
if [[ "$answer" =~ ^[oOyY]$ ]]; then
  rm -rf "$CONFIG_HOME/libreged-companion" "$CACHE_HOME/libreged-companion"
  echo "Configuration de confiance et copies temporaires supprimées."
else
  echo "Configuration conservée. Elle pourra être supprimée manuellement."
fi
