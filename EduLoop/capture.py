"""Short-lived OCR: coordinates and confidence only, no original image persistence."""
import base64,csv,hashlib,io,os,re,subprocess,unicodedata
from PIL import Image,ImageOps
from collections import OrderedDict

MARK=re.compile(r'^\s*(?:第\s*(\d{1,3})\s*题|[（(]\s*(\d{1,3})\s*[）)]|(?:Q\s*)?(\d{1,3})\s*(?:[、:：)]|\.(?!\d)))\s*',re.I)
ANSWER=re.compile(r'(?:学生答案|我的答案|作答|答|answer)\s*[:：]\s*(.+)$',re.I)
def group(lines):
    groups=[]
    for line in lines:
        text=line['text']
        match=MARK.match(unicodedata.normalize('NFKC',text))
        if match or not groups:
            groups.append(dict(part=next((x for x in match.groups() if x),None) if match else '',rows=[],uncertain=not match))
        g=groups[-1]
        g['rows'].append(line)
        g['uncertain'] |= line['confidence']<75
    used=set()
    for idx,g in enumerate(groups,1):
        part=g['part'] or '待核'+str(idx)
        if part in used:
            part+='-'+str(idx)
            g['uncertain']=True
        used.add(part)
        g['part']=part
        joined='\n'.join(r['text'] for r in g['rows'])
        g['text']=joined
        g['answer']=''
        ans=ANSWER.search(joined)
        if ans and joined[:ans.start()].strip():
            g['answer']=ans[1].strip()
            g['text']=joined[:ans.start()].strip()
        g['confidence']=min(r['confidence'] for r in g['rows'])
    return groups

def extract(raw):
    if len(raw)>10485760:raise ValueError('image too large')
    im=Image.open(io.BytesIO(raw))
    if im.format not in ('JPEG','PNG') or im.width*im.height>18000000:raise ValueError('image')
    im=ImageOps.exif_transpose(im)
    im.thumbnail((2600,3200))
    im=ImageOps.autocontrast(im.convert('L'))
    data=io.BytesIO();im.save(data,format='PNG')
    proc=subprocess.run(['tesseract','stdin','stdout','-l',os.getenv('OCR_LANG','chi_sim+eng'),'--psm','6','tsv'],
        input=data.getvalue(),capture_output=True,timeout=30,check=True)
    rows=OrderedDict()
    for token in csv.DictReader(io.StringIO(proc.stdout.decode()),delimiter='\t',quoting=csv.QUOTE_NONE):
        if token['level']!='5' or not token['text'].strip():continue
        key=tuple(token[k] for k in ['page_num','block_num','par_num','line_num'])
        rows.setdefault(key,[]).append(token)
    lines=[]
    for words in rows.values():
        x=min(int(w['left']) for w in words);y=min(int(w['top']) for w in words)
        right=max(int(w['left'])+int(w['width']) for w in words)
        bottom=max(int(w['top'])+int(w['height']) for w in words)
        text=re.sub(r'(?<=[一-龥]) +(?=[一-龥])','',' '.join(w['text'] for w in words))
        lines.append(dict(text=text,confidence=max(0,int(min(float(w['conf']) for w in words))),
                          rect=[x/im.width,y/im.height,(right-x)/im.width,(bottom-y)/im.height]))
    return dict(source=hashlib.sha256(raw).hexdigest(),lines=[l['text'] for l in lines],groups=group(lines))
