#!/usr/bin/env python3
"""Client-side DNS / TLS / LibreGED connectivity check. No credentials sent."""
import argparse
import http.client
import json
import socket
import ssl
from urllib.parse import urlsplit


def diagnostic(url, cafile=None):
    parsed=urlsplit(url)
    if (parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ('','/') or parsed.query or parsed.fragment):
        raise ValueError('Indiquez uniquement une adresse HTTPS LibreGED, sans identifiant ni chemin.')
    port=parsed.port if parsed.port is not None else 443
    if not 1<=port<=65535:raise ValueError('Port invalide')
    addresses=sorted({entry[4][0] for entry in socket.getaddrinfo(parsed.hostname,port,type=socket.SOCK_STREAM)})
    print('DNS / adresse : '+', '.join(addresses))
    context=ssl.create_default_context(cafile=cafile)
    connection=http.client.HTTPSConnection(parsed.hostname,port,context=context,timeout=8)
    try:
        connection.connect()
        print('TLS : certificat reconnu et nom vérifié ('+connection.sock.version()+')')
        connection.request('GET','/api/native/health')
        response=connection.getresponse();body=response.read(32769)
        if response.status!=200 or len(body)>32768:raise ValueError(f'LibreGED non accessible (HTTP {response.status}). Vérifiez le nom autorisé et le port.')
        value=json.loads(body)
        if not isinstance(value,dict) or value.get('app')!='LibreGED NG':raise ValueError('Le serveur ne répond pas comme LibreGED NG.')
        print('LibreGED NG : accessible, version '+str(value.get('version','inconnue')))
        return value
    finally:connection.close()


def main():
    parser=argparse.ArgumentParser(description='Vérifier l’accès HTTPS à LibreGED depuis un poste client')
    parser.add_argument('url',help='Adresse HTTPS de LibreGED')
    parser.add_argument('--ca-test',help='Certificat de confiance explicite, uniquement pour une recette isolée')
    args=parser.parse_args()
    try:diagnostic(args.url,args.ca_test)
    except ssl.SSLCertVerificationError:
        parser.exit(1,'Certificat non reconnu, expiré ou nom incorrect. Ne désactivez pas la vérification TLS.\n')
    except socket.gaierror:
        parser.exit(1,'Nom réseau introuvable. Vérifiez le DNS.\n')
    except (OSError,ValueError,http.client.HTTPException) as exc:
        parser.exit(1,'Diagnostic : '+str(exc)+'\n')

if __name__=='__main__':main()
