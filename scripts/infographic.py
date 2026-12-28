import argparse,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('brand');p.add_argument('output');p.add_argument('--font',required=True);a=p.parse_args()
q=json.loads(Path(a.plan).read_text());b=json.loads(Path(a.brand).read_text());c=b['colors'];rows=q['values']
if q.get('approved') is not True or not 1<=len(rows)<=5:raise ValueError('Approve 1 to 5 data points')
if any(not math.isfinite(float(r['value'])) or float(r['value'])<0 or not r.get('source') for r in rows):raise ValueError('Nonnegative sourced values required')
im=Image.new('RGB',(1080,1350),c['background']);d=ImageDraw.Draw(im)
def txt(x,y,s,n,color):
 f=ImageFont.truetype(a.font,n)
 while d.textlength(str(s),font=f)>900 and n>20:n-=2;f=ImageFont.truetype(a.font,n)
 if d.textlength(str(s),font=f)>900:raise ValueError('Text too long')
 d.text((x,y),str(s),font=f,fill=color)
txt(90,90,q['title'],64,c['foreground']);txt(90,180,q.get('unit',''),32,c['foreground'])
maxv=max(float(r['value']) for r in rows) or 1
for i,r in enumerate(rows):
 y=280+i*170;txt(90,y,r['label'],38,c['foreground']);txt(90,y+45,r['value'],32,c['foreground']);d.rectangle((90,y+90,90+int(900*float(r['value'])/maxv),y+120),fill=c['accent'])
txt(90,1200,b['name'],30,c['foreground'])
with Path(a.output).open('xb') as f:im.save(f,format='PNG')
