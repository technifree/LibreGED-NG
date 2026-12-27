"""Acquisition SANE locale/réseau : page simple et lot ADF, sans écrasement."""
import re
import shutil
import subprocess
from distribution_runtime import external_environment
from pathlib import Path

MAX_PAGE_BYTES = 60 * 1024 * 1024
MAX_DOCUMENT_BYTES = 200 * 1024 * 1024
MAX_SCAN_PAGES = 20
MAX_SCAN_BYTES = MAX_PAGE_BYTES  # Compatibilité avec les intégrations antérieures.


class ScannerError(Exception):
    pass


# Un périphérique SANE possède un identifiant structuré, jamais une balise HTML.
_DEVICE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.+-]{0,63}:[^\x00-\x1f<>]{1,220}\Z")


def list_scanners():
    """Ignore le HTML parfois renvoyé par les imprimantes réseau durant la découverte."""
    exe = shutil.which('scanimage')
    if not exe:
        return []
    try:
        proc = subprocess.run([exe, '--formatted-device-list=%d\t%v\t%m%n'],
                              capture_output=True, text=True, timeout=18, check=False, env=external_environment())
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return []
    devices = []
    seen = set()
    for line in proc.stdout.splitlines():
        fields = line.split('\t')
        if len(fields) != 3:
            continue
        identifier, vendor, model = (part.strip() for part in fields)
        if len(identifier) > 255 or not _DEVICE_ID.fullmatch(identifier):
            continue
        if any(('<' in part or '>' in part or
                any(ord(char) < 32 for char in part)) for part in (vendor, model)):
            continue
        if identifier in seen:
            continue
        seen.add(identifier)
        label = ' '.join(part for part in (vendor, model) if part) or identifier
        devices.append({'id': identifier, 'label': label[:150]})
        if len(devices) >= 25:
            break
    return devices


def _verify_png(image):
    if not image.is_file() or not (32 <= image.stat().st_size <= MAX_PAGE_BYTES):
        raise ScannerError('Une page numérisée est absente, vide ou dépasse 60 Mo.')
    with image.open('rb') as handle:
        if handle.read(8) != b'\x89PNG\r\n\x1a\n':
            raise ScannerError('Le scanner n’a pas produit une image PNG valide.')


def acquire_scan(device_id, png_path, pdf_path=None, resolution=300, *, pages=1,
                 source='auto', mode='auto', output='pdf'):
    """Capture jusqu'à 20 pages via ADF et assemble un PDF multipage avec img2pdf.

    En mode vitre/automatique seule une page est acceptée : on ne prétend pas
    pouvoir demander le changement de feuille à distance entre deux captures.
    """
    scanner = shutil.which('scanimage')
    if not scanner:
        raise ScannerError('SANE n’est pas installé sur le serveur.')
    if not isinstance(device_id, str) or device_id not in {d['id'] for d in list_scanners()}:
        raise ScannerError('Scanner indisponible ou non autorisé.')
    if type(resolution) is not int or resolution not in (150, 200, 300, 600):
        raise ScannerError('Résolution invalide.')
    if type(pages) is not int or not 1 <= pages <= MAX_SCAN_PAGES:
        raise ScannerError('Nombre de pages invalide (1 à 20).')
    if source not in ('auto', 'flatbed', 'adf'):
        raise ScannerError('Source de numérisation invalide.')
    if mode not in ('auto', 'color', 'gray', 'lineart'):
        raise ScannerError('Mode colorimétrique invalide.')
    if output not in ('pdf', 'png') or (pages > 1 and output != 'pdf'):
        raise ScannerError('Les numérisations multipages nécessitent le format PDF.')
    if pages > 1 and source != 'adf':
        raise ScannerError('Pour plusieurs pages, sélectionner le chargeur ADF.')
    if output == 'pdf' and pdf_path is None:
        raise ScannerError('Chemin du PDF de destination absent.')
    converter = shutil.which('img2pdf') if output == 'pdf' else None
    if pages > 1 and not converter:
        raise ScannerError('Le PDF multipage nécessite img2pdf sur Ubuntu Server.')

    image = Path(png_path)
    image.parent.mkdir(parents=True, exist_ok=True)
    command = [scanner, '--device-name='+device_id, '--format=png',
               '--resolution='+str(resolution)]
    if source == 'flatbed':
        command.append('--source=Flatbed')
    elif source == 'adf':
        command.append('--source=ADF')
    if mode != 'auto':
        command.append('--mode='+{'color':'Color','gray':'Gray','lineart':'Lineart'}[mode])

    if pages == 1:
        command.append('--output-file='+str(image))
    else:
        command.extend(['--batch=page-%03d.png', '--batch-count='+str(pages)])
    try:
        proc = subprocess.run(command, capture_output=True, text=True,
                              timeout=min(1800, 150 * pages + 60), check=False, env=external_environment(),
                              **({'cwd':str(image.parent)} if pages > 1 else {}))
    except subprocess.TimeoutExpired:
        raise ScannerError('Numérisation trop longue : délai dépassé.') from None
    except OSError:
        raise ScannerError('Impossible de lancer le scanner.') from None

    if pages > 1:
        images = sorted(image.parent.glob('page-*.png'))
        # Une alimentation ADF vide ou un bourrage ne doivent pas produire un PDF partiel.
        if proc.returncode or len(images) != pages:
            raise ScannerError('Numérisation ADF incomplète. Vérifiez le chargeur et le nombre de pages.')
    else:
        if proc.returncode:
            raise ScannerError('Numérisation impossible. Vérifiez la source et les options du scanner.')
        images = [image]
    total = 0
    for item in images:
        _verify_png(item)
        total += item.stat().st_size
        if total > MAX_DOCUMENT_BYTES:
            raise ScannerError('Numérisation trop volumineuse (200 Mo maximum).')
    if output == 'png':
        return image
    if not converter:
        # Comportement historique en absence d'img2pdf pour une seule page.
        return image

    pdf = Path(pdf_path)
    try:
        result = subprocess.run([converter, '--output', str(pdf), *map(str, images)],
                                capture_output=True, text=True, timeout=120, check=False, env=external_environment())
    except (OSError, subprocess.TimeoutExpired):
        raise ScannerError('Conversion PDF impossible.') from None
    if result.returncode or not pdf.is_file() or not (20 <= pdf.stat().st_size <= MAX_DOCUMENT_BYTES):
        raise ScannerError('Conversion PDF impossible ou fichier trop volumineux.')
    with pdf.open('rb') as handle:
        if handle.read(5) != b'%PDF-':
            raise ScannerError('PDF numérisé invalide.')
    return pdf
