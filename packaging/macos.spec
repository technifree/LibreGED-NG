# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import platform
ROOT = Path(SPECPATH).parent
a = Analysis([str(ROOT/'libreged_launcher.py')], pathex=[str(ROOT)],
    binaries=[], datas=[(str(ROOT/'web'), 'web'),
        (str(ROOT/'LICENSE'), '.'), (str(ROOT/'THIRD_PARTY_NOTICES.md'), '.'),
        (str(ROOT/'build/legal'), 'legal'), (str(ROOT/'build/release-docs'), 'docs'),
        (str(ROOT/'companion/LibreGED_Companion_v0.5.3.zip'), 'companion')],
    hiddenimports=['tkinter','_tkinter'],
    excludes=['Xlib','dbus_next','win32gui','win32event','win32security','win32process','pystray'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='LibreGED-NG',
    console=False, upx=False, target_arch=platform.machine())
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='LibreGED-NG')
app = BUNDLE(coll, name='LibreGED NG.app', icon=str(ROOT/'packaging/libreged.icns'),
    bundle_identifier='org.technifree.libreged-ng', version='1.0.0',
    info_plist={'CFBundleDisplayName':'LibreGED NG','NSHighResolutionCapable':True})

# Distinct LaunchServices identifier so Desktop and Portable can coexist.
portable_app = BUNDLE(coll, name='LibreGED NG Portable.app', icon=str(ROOT/'packaging/libreged.icns'),
    bundle_identifier='org.technifree.libreged-ng.portable', version='1.0.0',
    info_plist={'CFBundleDisplayName':'LibreGED NG Portable','NSHighResolutionCapable':True})
