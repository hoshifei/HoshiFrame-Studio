"""A narration script inside the project: text, its sections and which clip speaks each of them."""
import hashlib,html,re,zipfile
from pathlib import Path
MOST=200000
def validate(s):
    if not isinstance(s,dict) or set(s)!={'text','takes'} or not isinstance(s['text'],str) or len(s['text'])>MOST:raise ValueError('The script is damaged or longer than 200,000 characters.')
    t=s['takes']
    if not isinstance(t,dict) or len(t)>5000 or not all(isinstance(k,str) and isinstance(v,str) and len(k)<=40 and len(v)<=64 for k,v in t.items()):raise ValueError('The list of recorded sections is damaged.')
def sections(text):
    """Paragraphs with a stable name each. A changed paragraph gets a new name, so it counts as not recorded."""
    out=[];seen={}
    for part in re.split(r'\n[ \t\u00a0]*\n',text.replace('\r\n','\n').replace('\r','\n')):
        body=part.strip()
        if not body:continue
        key=hashlib.sha1(' '.join(body.split()).encode()).hexdigest()[:16];seen[key]=seen.get(key,0)+1
        out.append(dict(key=key+(f'-{seen[key]}' if seen[key]>1 else ''),text=body,words=max(1,len(body.split()))))
    return out
def load(path):
    """Text of a .txt, .md or .docx file. Nothing in the file is executed."""
    path=Path(path)
    if path.stat().st_size>5_000_000:raise ValueError('This file is larger than 5 MB.')
    if path.suffix.lower()=='.docx':
        try:
            with zipfile.ZipFile(path) as z:
                info=z.getinfo('word/document.xml')
                if info.file_size>30_000_000:raise ValueError('This document is too large.')
                xml=z.read(info).decode('utf8')
        except (zipfile.BadZipFile,KeyError):raise ValueError('This Word document could not be read.') from None
        # Only the letters are taken out. No XML parser, so no entities, links or macros.
        lines=[''.join('\n' if t.startswith('<w:br') else '\t' if t.startswith('<w:tab') else html.unescape(re.sub('<[^>]*>','',t)) for t in re.findall(r'<w:t(?: [^>]*)?>[^<]*</w:t>|<w:br ?/>|<w:tab/>',p)) for p in re.findall(r'<w:p[ >].*?</w:p>',xml,re.S)]
        return '\n\n'.join(l for l in lines if l.strip())[:MOST]
    raw=path.read_bytes()
    for name in (('utf-16',) if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else ('utf-8-sig','cp1252')):
        try:text=raw.decode(name);break
        except UnicodeDecodeError:pass
    else:raise ValueError('This text could not be read. Save it as UTF-8.')
    if '\0' in text:raise ValueError('This is not a text file.')
    return text[:MOST]
