import argparse,math
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('output');a=p.parse_args()
files=sorted(x for x in Path(a.folder).glob('*.png') if x.resolve()!=Path(a.output).resolve())
if not 1<=len(files)<=100:raise ValueError('Expected 1 to 100 PNGs')
cols=4;w,h=280,390
sheet=Image.new('RGB',(cols*w,math.ceil(len(files)/cols)*h),'#e8e8e8');d=ImageDraw.Draw(sheet)
for i,f in enumerate(files):
 x=(i%cols)*w;y=(i//cols)*h
 with Image.open(f) as im:
  thumb=ImageOps.contain(im.convert('RGB'),(w-20,h-40));sheet.paste(thumb,(x+(w-thumb.width)//2,y+8))
 d.text((x+10,y+h-25),f.name[:35],fill='black')
with Path(a.output).open('xb') as out:sheet.save(out,format='PNG')
