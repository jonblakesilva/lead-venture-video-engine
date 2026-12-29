import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('brand');p.add_argument('output');p.add_argument('--font',required=True);p.add_argument('--draft-letter',action='store_true');a=p.parse_args()
plan=json.loads(Path(a.plan).read_text());b=json.loads(Path(a.brand).read_text());c=b['colors'];slides=plan['slides'];style=plan.get('style','editorial')
if (plan.get('approved') is not True and not (a.draft_letter and style=='letter')) or not 3<=len(slides)<=20:raise ValueError('Approve 3 to 20 slides')
if style not in ['editorial','notebook','bold','photo','minimal','comparison','visual','letter']:raise ValueError('Unknown style')
out=Path(a.output);out.mkdir(parents=True,exist_ok=True);root=Path('public').resolve()
def font(n):return ImageFont.truetype(a.font,n)
def fit(d,text,width,height,maxsize):
 for n in range(maxsize,23,-2):
  f=font(n);lines=[];line=''
  for w in text.split():
   t=(line+' '+w).strip()
   if line and d.textlength(t,font=f)>width:lines.append(line);line=w
   else:line=t
  if line:lines.append(line)
  if len(lines)*int(n*1.3)<=height and all(d.textlength(l,font=f)<=width for l in lines):return f,lines,int(n*1.3)
 raise ValueError('Text does not fit')
for i,s in enumerate(slides):
 bg,fg,ac=c['background'],c['foreground'],c['accent']
 if style in ['notebook','minimal']:bg,fg,ac='#f5f2eb','#181818','#555555'
 if style=='bold' and i%2==0:bg,fg,ac=ac,bg,bg
 im=Image.new('RGB',(1080,1350),bg);d=ImageDraw.Draw(im);top=220;body_limit=1170
 if style=='letter':
  from letter import letter
  letter(im,b,s,i,len(slides),fit,font)
  with (out/f'slide-{i+1:02d}.png').open('xb') as h:im.save(h,format='PNG')
  continue
 if style=='photo' and s.get('photo') and s.get('photo_approved') is True:
  path=(root/s['photo']).resolve()
  if not path.is_relative_to(root):raise ValueError('Unsafe photo')
  with Image.open(path) as photo:im.paste(ImageOps.fit(photo.convert('RGB'),(1080,440)),(0,0))
  top=490
 if style=='visual':
  mode=s.get('layout','diagram')
  if mode=='photo' and s.get('photo') and s.get('photo_approved') is True:
   path=(root/s['photo']).resolve()
   if not path.is_relative_to(root):raise ValueError('Unsafe photo')
   with Image.open(path) as photo:im.paste(ImageOps.fit(photo.convert('RGB'),(900,430)),(90,710))
   body_limit=680
  elif mode=='diagram':
   labels=s.get('steps',[])
   if not 2<=len(labels)<=3:raise ValueError('Diagram requires 2 or 3 steps')
   body_limit=760
   for k,label in enumerate(labels):
    x=90+k*(900//len(labels));w=900//len(labels)-20
    d.rounded_rectangle((x,820,x+w,1100),radius=24,outline=ac,width=5)
    ff,ll,ss=fit(d,label,w-32,190,42)
    for j,l in enumerate(ll):d.text((x+16,860+j*ss),l,font=ff,fill=fg)
  elif mode=='stat':
   body_limit=720
   if not s.get('stat_source'):raise ValueError('Statistic needs source')
   ff,ll,ss=fit(d,str(s['stat']),900,340,160)
   for j,l in enumerate(ll):d.text((90,780+j*ss),l,font=ff,fill=ac)
  else:raise ValueError('Unknown or unapproved visual layout')
 if style=='notebook':
  for y in range(150,1200,65):d.line((80,y,1000,y),fill='#e5e0d6',width=2)
 if style=='comparison':d.rectangle((70,top-25,85,1100),fill=ac)
 if style!='photo' or top==220:d.text((90,70),b['name'],font=font(34),fill=fg)
 f,lines,step=fit(d,s['headline'],900,250 if style=='visual' else 350,94 if i==0 else 76)
 for j,l in enumerate(lines):d.text((90,top+j*step),l,font=f,fill=fg)
 y=top+len(lines)*step+40
 if s.get('body'):
  f,lines,step=fit(d,s['body'],900,body_limit-y,48)
  for j,l in enumerate(lines):d.text((90,y+j*step),l,font=f,fill=fg)
 d.rectangle((90,1240,90+int(900*(i+1)/len(slides)),1248),fill=ac)
 d.text((90,1270),f'{i+1:02d} / {len(slides):02d}',font=font(30),fill=fg)
 with (out/f'slide-{i+1:02d}.png').open('xb') as h:im.save(h,format='PNG')
