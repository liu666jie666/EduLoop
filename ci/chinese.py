"""Synthetic CJK exercise through the application OCR pipeline. No network or family data."""
import io,sys,os,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'EduLoop'))
import capture
os.environ['OCR_LANG']='chi_sim+eng'
langs=subprocess.check_output(['tesseract','--list-langs'],text=True).split()
assert {'chi_sim','eng'}<=set(langs),'Install tesseract-ocr-chi-sim and tesseract-ocr-eng'
path='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font=ImageFont.truetype(path,68,index=2)
page=Image.new('RGB',(1560,380),'white')
draw=ImageDraw.Draw(page)
for y,line in [(50,'1. 计算下面各题  36 + 25'),(205,'2. 数学练习  78 + 19')]:
    draw.text((42,y),line,font=font,fill='black')
out=io.BytesIO()
page.save(out,format='PNG')
result=capture.extract(out.getvalue())
print('Synthetic print OCR',result['lines'])
assert [g['part'] for g in result['groups']]==['1','2']
for g,expected in zip(result['groups'],[('计算','36','25'),('数学','78','19')]):
    assert all(t in g['text'].replace(' ','') for t in expected),g['text']
