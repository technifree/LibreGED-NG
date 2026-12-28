"""Shared provisioning front end: no GUI import unless explicitly requested."""
import getpass
import sys
from pathlib import Path
from datetime import datetime, timezone
from setup_profile import valid_hostname, tls_context, absolute_path
from server_service import prepare


def verify_certificate(cert, key, hostname):
    from cryptography import x509
    from cryptography.x509.oid import ExtensionOID
    import ipaddress
    hostname = valid_hostname(hostname)
    tls_context(str(cert), str(key))
    leaf = x509.load_pem_x509_certificate(Path(cert).read_bytes())
    now = datetime.now(timezone.utc)
    if not leaf.not_valid_before_utc <= now <= leaf.not_valid_after_utc:
        raise ValueError('Certificat expiré ou pas encore valide / Certificate outside validity period')
    try:
        san = leaf.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value
    except x509.ExtensionNotFound:
        raise ValueError('Certificat sans SAN / Certificate lacks SAN') from None
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        names = san.get_values_for_type(x509.DNSName)
        matched = any(n.lower() == hostname or (n.startswith('*.') and hostname.count('.') == n.count('.') and hostname.endswith(n[1:].lower())) for n in names)
    else:
        matched = address in san.get_values_for_type(x509.IPAddress)
    if not matched:
        raise ValueError('Nom du certificat incorrect / Certificate hostname mismatch')


def provision(data, web, payload, port):
    if not 1 <= int(port) <= 65535:
        raise ValueError('Port invalide / Invalid port')
    data = absolute_path(str(data))
    cert = absolute_path(payload['cert']); key = absolute_path(payload['key'])
    verify_certificate(cert, key, payload['hostname'])
    return prepare(data, web, payload, int(port))


def interactive(web, language='fr'):
    if not sys.stdin.isatty():
        raise ValueError('Terminal interactif requis / Interactive terminal required; use prepare --password-stdin')
    fr = language == 'fr'
    def ask(label, default=None):
        value = input(label + (f' [{default}]' if default else '') + ': ').strip()
        return value or default or ''
    data = ask('Dossier de données / Data directory')
    payload = dict(root=ask('Documents'), hostname=ask('Nom réseau / Hostname'),
                   cert=ask('Certificat PEM / PEM certificate'), key=ask('Clé PEM / PEM key'))
    port = int(ask('Port HTTPS', '8765'))
    payload['password'] = getpass.getpass('Mot de passe / Password: ')
    payload['confirmation'] = getpass.getpass('Confirmation: ')
    if ask('Créer le profil ? [oui/yes]' if fr else 'Create profile? [yes]').lower() not in ('oui','yes'):
        return 1
    root, settings = provision(data, web, payload, port)
    print(f"HTTPS: https://{settings['hostname']}:{settings['port']}/\nDocuments: {root}")
    return 0


def graphical(web, language='fr'):
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    fr = language == 'fr'
    root = tk.Tk(); root.title('LibreGED NG : Server'); root.columnconfigure(1, weight=1)
    fields = [('data','Dossier de données','Data directory',''),('root','Documents','Documents',''),('hostname','Nom réseau','Hostname',''),('port','Port HTTPS','HTTPS port','8765'),('cert','Certificat PEM','PEM certificate',''),('key','Clé PEM','PEM key',''),('password','Mot de passe','Password',''),('confirmation','Confirmation','Confirmation','')]
    values = {}
    for i,(name,fl,el,default) in enumerate(fields):
        ttk.Label(root,text=fl if fr else el).grid(row=i,column=0,padx=12,pady=6,sticky='w')
        var = tk.StringVar(value=default); values[name]=var
        ttk.Entry(root,textvariable=var,width=48,show='*' if name in ('password','confirmation') else '').grid(row=i,column=1,padx=8,pady=6,sticky='ew')
        if name in ('data','root','cert','key'):
            def choose(n=name,v=var):
                path = filedialog.askdirectory() if n in ('data','root') else filedialog.askopenfilename()
                if path: v.set(path)
            ttk.Button(root,text='…',command=choose).grid(row=i,column=2,padx=8)
    def submit():
        try:
            p={k:v.get() for k,v in values.items()}; data=p.pop('data'); port=p.pop('port')
            _, settings=provision(data,web,p,port)
            messagebox.showinfo('LibreGED NG',f"HTTPS: https://{settings['hostname']}:{settings['port']}/")
            root.destroy()
        except (ValueError,OSError,RuntimeError,KeyError) as exc:
            messagebox.showerror('LibreGED NG',str(exc))
    ttk.Button(root,text='Créer le profil' if fr else 'Create profile',command=submit).grid(row=len(fields),column=1,pady=12)
    root.mainloop(); return 0
