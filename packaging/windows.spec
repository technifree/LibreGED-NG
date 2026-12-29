# -*- mode: python ; coding: utf-8 -*-
# Windows x64 only: two bootloaders, one shared runtime and resources.
from pathlib import Path
import sys
sys.path.insert(0, SPECPATH)
from windows_runtime_policy import filter_binaries
ROOT = Path(SPECPATH).parent
icon = str(ROOT/'packaging/libreged.ico')
a = Analysis([str(ROOT/'libreged_launcher.py')], pathex=[str(ROOT)],
    binaries=[], datas=[(str(ROOT/'web'), 'web'),
        (str(ROOT/'LICENSE'), '.'), (str(ROOT/'THIRD_PARTY_NOTICES.md'), '.'),
        (str(ROOT/'build/legal'), 'legal'), (str(ROOT/'build/release-docs'), 'docs'),
        (str(ROOT/'companion/LibreGED_Companion_v0.5.3.zip'), 'companion')],
    hiddenimports=['tkinter','_tkinter','pystray._win32','PIL.PngImagePlugin',
        'win32gui','win32con','win32process','win32security','win32api','win32event','pywintypes','psutil','servicemanager','win32service','win32serviceutil'],
    excludes=['Xlib','dbus_next','gi'], noarchive=False)
a.binaries = filter_binaries(a.binaries)
pyz = PYZ(a.pure)
engine = EXE(pyz, a.scripts, [], exclude_binaries=True, name='LibreGED-NG',
    console=True, icon=icon, upx=False)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name='LibreGED',
    console=False, icon=icon, upx=False)
coll = COLLECT(engine, gui, a.binaries, a.datas, strip=False, upx=False, name='LibreGED-NG')
