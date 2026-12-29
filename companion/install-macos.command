#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
PYTHON="$(command -v python3 || true)"
if [[ -z "$PYTHON" ]] || ! "$PYTHON" -c 'import tkinter' >/dev/null 2>&1; then
  echo "Python 3 avec Tkinter est requis. Installez une distribution Python incluant Tk, puis relancez."
  read -r -p "Appuyez sur Entrée pour fermer."
  exit 1
fi
if ! command -v osacompile >/dev/null 2>&1; then
  echo "L'outil macOS osacompile est indisponible."
  exit 1
fi

APP="$HOME/Applications/LibreGED Companion.app"
mkdir -p "$HOME/Applications"
rm -rf "$APP"

SCRIPT="$(mktemp -t libreged-companion)"
cat > "$SCRIPT" <<'APPLESCRIPT'
on open location this_url
    set app_path to POSIX path of (path to me)
    set launcher to app_path & "Contents/MacOS/launch-companion"
    do shell script quoted form of launcher & " " & quoted form of this_url
end open location
APPLESCRIPT

osacompile -o "$APP" "$SCRIPT"
rm -f "$SCRIPT"

CONTENTS="$APP/Contents"
mkdir -p "$CONTENTS/Resources" "$CONTENTS/MacOS"
cp "$HERE/companion.py" "$CONTENTS/Resources/companion.py"
for notice in LICENSE THIRD_PARTY_NOTICES.md; do
  if [[ -f "$HERE/$notice" ]]; then cp "$HERE/$notice" "$CONTENTS/Resources/$notice"; fi
done
cat > "$CONTENTS/MacOS/launch-companion" <<EOF
#!/bin/sh
exec "$PYTHON" "$CONTENTS/Resources/companion.py" "\$@"
EOF
chmod 700 "$CONTENTS/MacOS/launch-companion" "$CONTENTS/Resources/companion.py"

PLIST="$CONTENTS/Info.plist"
PLISTBUDDY="/usr/libexec/PlistBuddy"
"$PLISTBUDDY" -c "Set :CFBundleName LibreGED Companion" "$PLIST" 2>/dev/null || "$PLISTBUDDY" -c "Add :CFBundleName string LibreGED Companion" "$PLIST"
"$PLISTBUDDY" -c "Set :CFBundleIdentifier org.technifree.libreged.companion" "$PLIST" 2>/dev/null || "$PLISTBUDDY" -c "Add :CFBundleIdentifier string org.technifree.libreged.companion" "$PLIST"
"$PLISTBUDDY" -c "Add :CFBundleURLTypes array" "$PLIST" 2>/dev/null || true
"$PLISTBUDDY" -c "Add :CFBundleURLTypes:0 dict" "$PLIST" 2>/dev/null || true
"$PLISTBUDDY" -c "Add :CFBundleURLTypes:0:CFBundleURLName string LibreGED document opener" "$PLIST" 2>/dev/null || true
"$PLISTBUDDY" -c "Add :CFBundleURLTypes:0:CFBundleURLSchemes array" "$PLIST" 2>/dev/null || true
"$PLISTBUDDY" -c "Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string libreged" "$PLIST" 2>/dev/null || true

/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" 2>/dev/null || true
echo "LibreGED Companion installé dans ~/Applications."
echo "Aucun service permanent ni port réseau n'a été créé."
echo "L'application n'est pas signée/notarisée dans cette version expérimentale."
