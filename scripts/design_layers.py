"""Layer-based 1080x1350 graphics renderer. Approved local assets only."""
import argparse,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
def render(plan,brand,font_path,root):
 if plan.get('approved') is not True:raise ValueError('Approval required')
 W,H=1080,1350;c=brand['colors'];im=Image.new('RGBA',(W,H),c['background']);root=Path(root).resolve()
 def color(v):return c.get(v,v)
 for l in plan['layers']:
  x,y,w,h=[int(l[k]) for k in ('x','y','w','h')]
  if min(x,y)<0 or min(w,h)<1 or x+w>W or y+h>H:raise ValueError('Layer outside canvas')
  tile=Image.new('RGBA',(w,h));d=ImageDraw.Draw(tile);kind=l['type'];fg=color(l.get('color','foreground'))
  if kind=='gradient':
   from PIL import ImageColor
   a=ImageColor.getrgb(color(l.get('from','background')));b=ImageColor.getrgb(color(l.get('to','accent')))
   for j in range(h):d.line((0,j,w,j),fill=tuple(round(u+(v-u)*j/max(1,h-1)) for u,v in zip(a,b)))
  elif kind=='dots':
   for j in range(8,h,24):
    for i in range(8,w,24):d.ellipse((i,j,i+3,j+3),fill=fg)
  elif kind=='panel':d.rounded_rectangle((0,0,w-1,h-1),radius=min(32,w//2,h//2),fill=fg)
  elif kind=='arrow':
   d.line((8,h//2,w-12,h//2),fill=fg,width=6);d.polygon([(w-1,h//2),(max(0,w-30),max(0,h//2-15)),(max(0,w-30),min(h-1,h//2+15))],fill=fg)
  elif kind=='image':
   if l.get('asset_approved') is not True:raise ValueError('Unapproved image')
   p=(root/l['asset']).resolve()
   if not p.is_relative_to(root):raise ValueError('Unsafe asset')
   with Image.open(p) as src:
    src=src.convert('RGBA')
    if l.get('fit')=='contain':
     src=ImageOps.contain(src,(w,h));tile.alpha_composite(src,((w-src.width)//2,h-src.height))
    else:tile=ImageOps.fit(src,(w,h))
  elif kind=='text':
   for n in range(min(180,int(l.get('size',80))),19,-2):
    f=ImageFont.truetype(font_path,n);lines=[];line=''
    for word in l['text'].split():
     trial=(line+' '+word).strip()
     if line and d.textlength(trial,font=f)>w:lines.append(line);line=word
     else:line=trial
    if line:lines.append(line)
    step=math.ceil(n*1.25)
    if lines and len(lines)*step<=h and all(d.textlength(t,font=f)<=w for t in lines):break
   else:raise ValueError('Text does not fit')
   for i,t in enumerate(lines):d.text((0,i*step),t,font=f,fill=fg,anchor='lt')
  else:raise ValueError('Unknown layer '+kind)
  im.alpha_composite(tile,(x,y))
 return im.convert('RGB')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('brand');p.add_argument('output');p.add_argument('--font',required=True);a=p.parse_args()
 im=render(json.loads(Path(a.plan).read_text()),json.loads(Path(a.brand).read_text()),a.font,'public')
 with Path(a.output).open('xb') as f:im.save(f,format='PNG')
