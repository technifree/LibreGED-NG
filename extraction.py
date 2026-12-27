"""Extraction de texte sans dépendance Python externe.
Le traitement des fichiers Office se fait en mémoire, avec limites de taille.
"""
import email
from email import policy
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
from distribution_runtime import external_environment
import xml.etree.ElementTree as ET
import zipfile

TEXT_EXT = {'.txt','.md','.markdown','.csv','.tsv','.json','.jsonl','.xml','.html','.htm','.css','.js','.py','.php','.ini','.cfg','.log','.sh','.yaml','.yml','.sql','.bat','.ps1','.svg','.mhtml','.mht','.rst'}
OFFICE_EXT = {'.docx','.xlsx','.pptx','.odt','.ods','.odp','.doc','.xls','.ppt','.rtf','.docm','.xlsm','.pptm','.dotx','.dotm','.xltx','.xltm','.potx','.potm'}
PDF_EXT = {'.pdf'}
IMAGE_EXT = {'.png','.jpg','.jpeg','.gif','.webp','.bmp'}

class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','template'):self.hidden+=1
        if tag in ('p','div','br','li','tr','h1','h2','h3','h4','section'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style','template'):self.hidden=max(0,self.hidden-1)
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def html_text(value):
    parser=HTMLText();parser.feed(value);return ''.join(parser.parts)

def read_text(path, limit=2_000_000):
    with path.open('rb') as f: b=f.read(limit+1)
    if len(b)>limit: b=b[:limit]
    if b.startswith((b'\xff\xfe',b'\xfe\xff')):
        return b.decode('utf-16','replace')
    if b'\x00' in b[:4096]: return '[Fichier non textuel]'
    for encoding in ['utf-8-sig','utf-16','cp1252']:
        try:return b.decode(encoding)
        except UnicodeError:pass
    return b.decode('utf-8','replace')

def zip_xml_text(path, max_total=14_000_000):
    ext=path.suffix.lower()
    if ext in ('.docx','.docm','.dotx','.dotm'): prefix='word/document.xml';match=lambda p:p==prefix
    elif ext in ('.pptx','.pptm','.potx','.potm'): match=lambda p:p.startswith('ppt/slides/slide') and re.fullmatch(r'ppt/slides/slide\d+\.xml',p) is not None
    elif ext in ('.xlsx','.xlsm','.xltx','.xltm'): match=lambda p:p=='xl/sharedStrings.xml' or bool(re.fullmatch(r'xl/worksheets/sheet\d+\.xml',p))
    else: match=lambda p:p=='content.xml'
    parts=[];total=0;text_len=0
    try:
        with zipfile.ZipFile(path) as z:
            names=[n for n in z.namelist() if match(n)]
            def order(n):
                m=re.search(r'(\d+)\.xml$',n)
                return int(m.group(1)) if m else 0
            names.sort(key=order)
            for n in names[:1000]:
                info=z.getinfo(n)
                if info.file_size>6_000_000 or total+info.file_size>max_total: break
                raw=z.read(info);total+=len(raw)
                root=ET.fromstring(raw)
                if ext in ('.xlsx','.xlsm','.xltx','.xltm'):
                    for cell in root.iter():
                        if cell.tag.rsplit('}',1)[-1] in ('t','v') and cell.text:
                            parts.append(cell.text);text_len+=len(cell.text)
                else:
                    for el in root.iter():
                        tag=el.tag.rsplit('}',1)[-1]
                        if tag in ('t','p','span','a','h','text') and el.text and el.text.strip():
                            parts.append(el.text);text_len+=len(el.text)
                if text_len>2_000_000:break
    except (zipfile.BadZipFile,ET.ParseError,RuntimeError,KeyError):return ''
    return '\n'.join(parts)[:2_000_000]

def eml_text(path):
    with path.open('rb') as f: msg=email.message_from_binary_file(f,policy=policy.default)
    header='\n'.join(f'{k}: {msg.get(k, "")}' for k in ('From','To','Date','Subject'))
    body=msg.get_body(preferencelist=('plain','html')) if msg.is_multipart() else msg
    if body:
        value=body.get_content()
        if not isinstance(value,str):value='[Pièce jointe non prévisualisée]'
        return header+'\n\n'+(html_text(value) if body.get_content_type()=='text/html' else value[:2_000_000])
    return header

def legacy_office_text(path):
    """Extraction optionnelle sans modifier le document d'origine.

    Les anciens formats binaires ne sont pas des ZIP XML. Les outils externes
    éventuels sont invoqués sans shell et avec timeout / taille de sortie bornés.
    """
    ext=path.suffix.lower()
    commands={
        '.doc':(('antiword',['-w','0']),('catdoc',[])),
        '.xls':(('xls2csv',[]),),
        '.ppt':(('catppt',[]),),
        '.rtf':(('unrtf',['--text']),),
    }
    for exe,args in commands.get(ext,()):
        program=shutil.which(exe)
        if not program:continue
        try:
            result=subprocess.run([program,*args,str(path)],timeout=18,
                                  capture_output=True,check=False, env=external_environment())
            if result.returncode!=0 or not result.stdout:continue
            raw=result.stdout[:2_000_000]
            for enc in ('utf-8-sig','cp1252'):
                try:return raw.decode(enc)
                except UnicodeDecodeError:pass
            return raw.decode('utf-8','replace')
        except (OSError,subprocess.TimeoutExpired):continue
    return ''

def extract_text(path, index=False):
    ext=path.suffix.lower()
    size=path.stat().st_size
    if index and size>30_000_000:return ''
    if ext in TEXT_EXT:
        result=read_text(path,2_000_000 if index else 1_000_000)
        return html_text(result) if ext in ('.html','.htm','.mhtml','.mht') else result
    if ext=='.eml':return eml_text(path)
    if ext in ('.docx','.xlsx','.pptx','.odt','.ods','.odp','.docm','.xlsm','.pptm','.dotx','.dotm','.xltx','.xltm','.potx','.potm'):
        return zip_xml_text(path)
    if ext in ('.doc','.xls','.ppt','.rtf'):
        return legacy_office_text(path)
    if ext=='.pdf' and shutil.which('pdftotext'):
        try:
            p=subprocess.run(['pdftotext','-layout',str(path),'-'],timeout=20,capture_output=True,check=False, env=external_environment())
            if p.returncode==0:return p.stdout[:2_000_000].decode('utf-8','replace')
        except (OSError,subprocess.TimeoutExpired):pass
    return ''
