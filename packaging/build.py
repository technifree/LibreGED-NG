#!/usr/bin/env python3
"""Build a native one-directory bundle on the current host (developer tool)."""
import argparse
import importlib.util
from importlib.metadata import version
import json
import platform
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def command():
    if sys.platform == 'win32':
        return [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                '--distpath', str(ROOT/'dist'), '--workpath', str(ROOT/'build'),
                str(ROOT/'packaging/windows.spec')]
    if sys.platform == 'darwin':
        return [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                '--distpath', str(ROOT/'dist'), '--workpath', str(ROOT/'build'),
                str(ROOT/'packaging/macos.spec')]
    # Using explicit data destinations preserves server.BASE / web and companion ZIP.
    tray = ['--hidden-import', 'pystray._xorg', '--collect-submodules', 'Xlib', '--hidden-import', 'PIL.PngImagePlugin'] if sys.platform == 'linux' else []
    return [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
            '--console', '--name', 'LibreGED-NG', '--paths', str(ROOT),
            '--distpath', str(ROOT / 'dist'), '--workpath', str(ROOT / 'build'),
            '--specpath', str(ROOT / 'build'),
            '--add-data', f'{ROOT / "web"}:web',
            '--add-data', f'{ROOT / "LICENSE"}:.',
            '--add-data', f'{ROOT / "THIRD_PARTY_NOTICES.md"}:.',
            '--add-data', f'{ROOT / "build/legal"}:legal',
            '--add-data', f'{ROOT / "build/release-docs"}:docs',
            '--add-data', f'{ROOT / "companion" / "LibreGED_Companion_v0.5.3.zip"}:companion',
            '--hidden-import', 'tkinter', '--hidden-import', '_tkinter',
            '--exclude-module', 'readline', '--exclude-module', 'rlcompleter',
             *tray, str(ROOT / 'libreged_launcher.py')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--print-command', action='store_true')
    args = parser.parse_args()
    cmd = command()
    if args.print_command:
        print(json.dumps(cmd, ensure_ascii=False))
        return 0
    if importlib.util.find_spec('PyInstaller') is None:
        parser.exit(1, 'PyInstaller absent. Installer packaging/requirements-build.txt dans un environnement de compilation.\n')
    if sys.platform == 'linux' and any(importlib.util.find_spec(m) is None for m in ('pystray','PIL','Xlib','dbus_next')):
        parser.exit(1, 'Installer les dépendances actualisées / Install updated packaging/requirements-build.txt.\n')
    if sys.platform == 'win32':
        if platform.machine().lower() not in ('amd64','x86_64') or __import__('struct').calcsize('P') != 8:
            parser.exit(1, 'Windows x64 Python and host required.\n')
        if any(importlib.util.find_spec(m) is None for m in ('pystray','PIL','win32gui','win32event','win32security','psutil')):
            parser.exit(1, 'Installer les dépendances actualisées / Install updated packaging/requirements-build.txt.\n')
    subprocess.run([sys.executable, str(ROOT / 'libreged_launcher.py'), '--self-check'], cwd=ROOT, check=True)
    (ROOT / "build").mkdir(exist_ok=True)
    from collect_legal import collect
    collect(ROOT / "build/legal")
    if sys.platform in ('win32', 'linux'):
        from windows_source_notice import collect as collect_windows_source
        collect_windows_source(ROOT / 'build/legal')
    if sys.platform == 'linux':
        from linux_release_notices import collect as collect_linux_notices
        collect_linux_notices(ROOT / 'build/legal')
    import shutil
    docs = ROOT / "build/release-docs"
    docs.mkdir(exist_ok=True)
    for name in ("README.md", "README_EN.md", "GUIDE_UTILISATEUR.md", "USER_GUIDE.md", "SERVER.md", "SERVER_EN.md", "PORTABLE.md", "WINDOWS.md", "MACOS.md", "GUIDE_COMPANION.md", "GUIDE_SAUVEGARDE.md", "GUIDE_SAUVEGARDE_EN.md", "SECURITY.md", "BUILD_FROM_SOURCE.md"):
        shutil.copyfile(ROOT / name, docs / name)
    subprocess.run(cmd, cwd=ROOT, check=True)
    if sys.platform == 'win32':
        from windows_runtime_policy import verify
        verify(ROOT / 'dist/LibreGED-NG')
    binary = ROOT / 'dist' / 'LibreGED-NG' / ('LibreGED-NG.exe' if sys.platform == 'win32' else 'LibreGED-NG')
    if sys.platform == 'darwin':
        binary = ROOT/'dist/LibreGED NG.app/Contents/MacOS/LibreGED-NG'
    if sys.platform == 'linux':
        from linux_runtime_policy import remove_host_runtimes, verify
        remove_host_runtimes(ROOT / 'dist/LibreGED-NG')
        verify(ROOT / 'dist/LibreGED-NG')
    result = subprocess.run([str(binary), '--self-check'], cwd=ROOT, check=True, capture_output=True, text=True)
    report = json.loads(result.stdout)
    if report.get('frozen') is not True or not report.get('crypto') or not report.get('resources') or (sys.platform == 'linux' and (report.get('tray_modules') is not True or report.get('native_tray_modules') is not True)):
        raise RuntimeError('Frozen bundle self-check failed')
    if sys.platform == 'win32' and (not report.get('win32_modules') or not (binary.parent/'LibreGED.exe').is_file()):
        raise RuntimeError('Windows GUI or Win32 modules missing')
    subprocess.run([sys.executable, str(ROOT / 'packaging' / 'smoke_distribution.py'), '--binary', str(binary)], cwd=ROOT, check=True)
    if sys.platform == 'win32':
        subprocess.run([sys.executable, str(ROOT/'tests/smoke_windows_ipc.py'), '--binary', str(binary)], cwd=ROOT, check=True)
    details = {'platform': platform.platform(), 'machine': platform.machine(),
               'pyinstaller': version('PyInstaller'), 'bundle': report, 'smoke': 'passed'}
    if sys.platform == 'win32': details['win32_ipc_smoke'] = 'passed'
    report_path = ROOT/'dist/macos-build-report.json' if sys.platform == 'darwin' else binary.parent/'build-report.json'
    report_path.write_text(json.dumps(details, indent=2), encoding='utf-8')
    bundle = ROOT/'dist/LibreGED NG.app' if sys.platform == 'darwin' else binary.parent
    (ROOT/'build/legal/bundle-files.json').write_text(json.dumps({
        'bundle': bundle.name, 'report': details,
        'files': sorted(x.relative_to(bundle).as_posix() for x in bundle.rglob('*') if x.is_file() or x.is_symlink())
    }, indent=2), encoding='utf-8')
    print(json.dumps(details, indent=2))
    print('Bundle:', binary.parent)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
