#!/usr/bin/env python3
"""Disposable elevated SCM/launchd lifecycle test, on hosted CI only."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import urllib.request
import subprocess
import sys
import tempfile
import time
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]
HOST = 'ged.example.test'


def make_cert(base):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-datetime.timedelta(minutes=5)).not_valid_after(now+datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST), x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), False)
            .sign(key, hashes.SHA256()))
    (base/'cert.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (base/'key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    if sys.platform != 'win32': (base/'key.pem').chmod(0o600)


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, timeout=220, **kwargs)


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true' or sys.platform not in ('win32','darwin'):
        raise RuntimeError('Hosted CI only')
    windows = sys.platform == 'win32'
    base = Path(tempfile.mkdtemp(prefix='libreged-server-ci-', dir=os.environ['ProgramData'] if windows else None)).resolve()
    bundle = (Path(os.environ['ProgramFiles'])/'LibreGED NG Server' if windows else Path('/Applications/LibreGED NG Server CI.app'))
    plist = Path('/Library/LaunchDaemons/org.technifree.libreged-ng.server.plist')
    label = 'system/org.technifree.libreged-ng.server'
    created = installed = False
    try:
        if bundle.exists() or (not windows and plist.exists()): raise RuntimeError('Existing installation; refusing')
        if windows:
            import win32service as scm
            manager = scm.OpenSCManager(None,None,scm.SC_MANAGER_CONNECT)
            try:
                try: existing = scm.OpenService(manager,'LibreGEDNGServer',scm.SERVICE_QUERY_STATUS)
                except Exception as exc:
                    if getattr(exc,'winerror',None) != 1060: raise
                else:
                    scm.CloseServiceHandle(existing); raise RuntimeError('Existing service; refusing')
            finally: scm.CloseServiceHandle(manager)
            bundle.mkdir(); created=True
            shutil.copytree(ROOT/'dist/LibreGED-NG',bundle,dirs_exist_ok=True)
            exe=bundle/'LibreGED-NG.exe'
        else:
            if subprocess.run(['sudo','launchctl','print',label],capture_output=True).returncode == 0:
                raise RuntimeError('Existing launchd service; refusing')
            created=True
            run('sudo','ditto',ROOT/'dist/LibreGED NG.app',bundle)
            exe=bundle/'Contents/MacOS/LibreGED-NG'
        docs=base/'Documents'; docs.mkdir(); (docs/'document.txt').write_text('server test',encoding='utf-8')
        data=base/'Data'; make_cert(base)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        run(exe,'--server-config','prepare','--data',data,'--root',docs,'--hostname',HOST,'--port',port,
            '--cert',base/'cert.pem','--key',base/'key.pem','--password-stdin',input='ci-only-test-password-123\n',text=True)
        if windows:
            # Grant the low-privilege built-in service account access to this disposable profile only.
            run('icacls',base,'/grant','*S-1-5-19:(OI)(CI)M','/T')
            run(exe,'--windows-service-admin','install','--data',data); installed=True
            start=lambda: run(exe,'--windows-service-admin','start')
            stop=lambda: run(exe,'--windows-service-admin','stop')
            restart=lambda: run(exe,'--windows-service-admin','restart')
        else:
            unit=base/'service.plist'
            with unit.open('wb') as out:
                run(exe,'--server-config','launchd','--data',data,'--user',os.environ['USER'],stdout=out)
            run('plutil','-lint',unit)
            run('sudo','install','-o','root','-g','wheel','-m','0644',unit,plist); installed=True
            start=lambda: run('sudo','launchctl','bootstrap','system',plist)
            stop=lambda: run('sudo','launchctl','bootout',label)
            restart=lambda: (stop(), start())
        sys.path.insert(0,str(ROOT))
        from runtime_profile import ProfileLock
        context=ssl.create_default_context(cafile=str(base/'cert.pem'))
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context))
        def health():
            req=urllib.request.Request(f'https://127.0.0.1:{port}/api/native/health',headers={'Host':f'{HOST}:{port}'})
            for _ in range(90):
                try:
                    with opener.open(req,timeout=2) as response:
                        if json.load(response)['app']=='LibreGED NG': return
                except OSError: pass
                time.sleep(1)
            raise RuntimeError('HTTPS service did not become ready')
        def released():
            for _ in range(180):
                try:
                    with ProfileLock(data): pass
                    return
                except RuntimeError: time.sleep(1)
            raise RuntimeError('Service did not release profile lock')
        start(); health()
        if windows: restart()
        else: stop(); released(); start()
        health(); stop(); released()
        if windows:
            run(exe,'--windows-service-admin','enable'); run(exe,'--windows-service-admin','disable')
            run(exe,'--windows-service-admin','remove'); installed=False
        else:
            run('sudo','rm',plist); installed=False
        with ProfileLock(data): pass
        assert (data/'ged.sqlite3').is_file() and (docs/'document.txt').read_text()=='server test'
        print('PASS: native service, HTTPS, restart, shutdown, profile lock and documents')
    finally:
        if installed:
            if windows:
                subprocess.run([str(exe),'--windows-service-admin','stop'],timeout=200)
                subprocess.run([str(exe),'--windows-service-admin','remove'],timeout=30)
            else:
                subprocess.run(['sudo','launchctl','bootout',label],timeout=200)
                subprocess.run(['sudo','rm','-f',str(plist)],timeout=30)
        if (base/'Data/libreged.log').exists():
            print((base/'Data/libreged.log').read_text(encoding='utf-8',errors='replace')[-5000:])
        if created:
            if windows: shutil.rmtree(bundle)
            else: run('sudo','rm','-rf',bundle)
        shutil.rmtree(base)


if __name__ == '__main__': main()
