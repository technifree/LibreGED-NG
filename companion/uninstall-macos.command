#!/bin/bash
set -euo pipefail
APP="$HOME/Applications/LibreGED Companion.app"
 /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$APP" 2>/dev/null || true
rm -rf "$APP"
read -r -p "Supprimer aussi les serveurs approuvés et copies temporaires du compagnon ? [o/N] " answer
if [[ "$answer" =~ ^[oOyY]$ ]]; then
  rm -rf "$HOME/Library/Application Support/LibreGED/Companion" "$HOME/Library/Caches/LibreGED/Companion"
fi
echo "Programme et association libreged:// supprimés."
