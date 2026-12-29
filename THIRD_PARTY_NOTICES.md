# Composants tiers / Third-party components

LibreGED NG is MIT-licensed; that license does not replace third-party terms.
The build includes a `legal/` directory with installed Python distribution metadata,
available license files, a Python runtime license when found, and an exact build-environment inventory.
This inventory is deliberately broader than the bundled modules; it is not an audited SBOM.
Review it against the actual binaries before public distribution.

Components to review: CPython, SQLite, Tcl/Tk, OpenSSL, cryptography and its Rust/C dependencies,
CFFI, pycparser, PyInstaller (including bootloader exception), Pillow, pystray,
python-xlib, dbus-next, pywin32, psutil and their transitive dependencies.
The Linux AppImage runtime and Windows Inno Setup installer also require redistribution review.
LibreOffice, Poppler/pdftotext and scanning tools are optional external programs, not licensed by LibreGED NG.

Les notices collectées automatiquement ne constituent pas une validation juridique.
Vérifier également les droits des ressources graphiques et de Companion avant diffusion publique.

Windows and Linux use Pystray 0.19.5 under LGPL v3; see `legal/pystray-0.19.5/`
for GPL/LGPL texts and `legal/lgpl-source/` for the upstream and installed source.
See `docs/BUILD_FROM_SOURCE.md` for modification and rebuilding instructions.
Modification and reverse engineering to debug library modifications are permitted.
