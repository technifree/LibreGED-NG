#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$(command -v python3 || true)"
if [[ -z "$PYTHON" ]]; then
  echo "Python 3 est requis. Installez python3 et python3-tk, puis relancez." >&2
  exit 1
fi
if ! "$PYTHON" -c 'import tkinter' >/dev/null 2>&1; then
  echo "Tkinter est absent. Sous Debian/LMDE/Ubuntu : sudo apt install python3-tk" >&2
  exit 1
fi

APP_DIR="$HOME/.local/lib/libreged-companion"
BIN_DIR="$HOME/.local/bin"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
DESKTOP_DIR="$DATA_HOME/applications"
mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$CONFIG_HOME"
install -m 700 "$HERE/companion.py" "$APP_DIR/companion.py"
for notice in LICENSE THIRD_PARTY_NOTICES.md; do
  if [[ -f "$HERE/$notice" ]]; then install -m 644 "$HERE/$notice" "$APP_DIR/$notice"; fi
done

cat > "$BIN_DIR/libreged-companion" <<EOF
#!/bin/sh
exec "$PYTHON" "$APP_DIR/companion.py" "\$@"
EOF
chmod 700 "$BIN_DIR/libreged-companion"

cat > "$DESKTOP_DIR/libreged-companion.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=LibreGED Companion
Comment=Ouvre les documents LibreGED dans les applications locales
Exec="$BIN_DIR/libreged-companion" %u
Terminal=false
NoDisplay=true
MimeType=x-scheme-handler/libreged;
Categories=Office;
EOF

cat > "$DESKTOP_DIR/libreged-companion-settings.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=LibreGED Companion Settings
Name[fr]=Paramètres LibreGED Companion
Comment=Manage trusted libraries and certificates
Comment[fr]=Gérer les bibliothèques et certificats autorisés
Exec="$BIN_DIR/libreged-companion" --settings
Terminal=false
Categories=Office;
EOF

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" || true
command -v xdg-mime >/dev/null 2>&1 && xdg-mime default libreged-companion.desktop x-scheme-handler/libreged || true

echo "LibreGED Companion installé pour l'utilisateur courant."
echo "Aucun service permanent ni port réseau n'a été créé."
