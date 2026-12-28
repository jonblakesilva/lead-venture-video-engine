"""Render photo-aware quote cards to PNG with Pillow. Local assets only."""
import argparse,json,re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('brand');p.add_argument('output');p.add_argument('--font',required=True,help='Path to licensed bold TTF');p.add_argument('--size',choices=['portrait','square','story','landscape'],default='portrait');a=p.parse_args()
W,H={'portrait':(1080,1350),'square':(1080,1080),'story':(1080,1920),'landscape':(1920,1080)}[a.size]
b=json.loads(Path(a.brand).read_text());c=b['colors'];out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
root=Path('public').resolve()
def asset(name):
 path=(root/name).resolve()
 if not path.is_relative_to(root):raise ValueError('Unsafe asset path')
 return Image.open(path).convert('RGB')
def font(n):return ImageFont.truetype(a.font,n)
def wrap(draw,s,f,width):
 lines=[];line=''
 for word in s.split():
  trial=(line+' '+word).strip()
  if draw.textlength(trial,font=f)>width:
   if line:lines.append(line)
   line=word
  else:line=trial
 if line:lines.append(line)
 return lines
for q in json.loads(Path(a.plan).read_text())['quotes']:
 if q.get('approved') is not True:continue
 name=q['id'];quote=q['quote'].strip()
 if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or not quote or quote not in q['source_excerpt']:raise ValueError('Invalid quote')
 photo=asset(q['photo']) if q.get('photo') and q.get('photo_approved') is True else None
 for style in ['editorial','portrait','cinematic','magazine','minimal','statement']:
  im=Image.new('RGB',(W,H),c['background']);d=ImageDraw.Draw(im);pad=int(min(W,H)*.08);fg=c['foreground'];accent=c['accent'];x=pad;y=int(H*.23);width=W-2*pad;bottom=int(H*.78)
  if style=='minimal':
   im.paste('#f5f2eb',(0,0,W,H));fg='#181818';accent='#555555'
  if style=='portrait' and photo:
   pw=int(W*.42);im.paste(ImageOps.fit(photo,(pw,H),centering=(.5,.35)),(W-pw,0));width=W-pw-2*pad
  if style=='cinematic' and photo:
   im=ImageOps.fit(photo,(W,H),centering=(.5,.35));im=Image.blend(im,Image.new('RGB',(W,H),'black'),.68);fg='#ffffff'
  if style=='magazine' and photo:
   ph=int(H*.35);im.paste(ImageOps.fit(photo,(W,ph),centering=(.5,.35)),(0,0));y=ph+pad;bottom=int(H*.82)
  if style=='editorial' and photo:
   side=int(min(W,H)*.14);head=ImageOps.fit(photo,(side,side),centering=(.5,.35));mask=Image.new('L',(side,side));ImageDraw.Draw(mask).ellipse((0,0,side-1,side-1),fill=255);im.paste(head,(pad,pad),mask)
  d=ImageDraw.Draw(im)
  if style=='statement':d.rectangle((0,0,int(W*.025),H),fill=accent)
  if style not in ('magazine','editorial') or not photo:d.text((pad,pad),'“',font=font(int(min(W,H)*.13)),fill=accent)
  for n in range(int(min(W,H)*.082),23,-2):
   f=font(n);lines=wrap(d,quote,f,width);step=int(n*1.3)
   if len(lines)*step<=bottom-y and all(d.textlength(line,font=f)<=width for line in lines):break
  else:raise ValueError('Quote does not fit: '+name)
  for i,line in enumerate(lines):d.text((x,y+i*step),line,font=f,fill=fg)
  label=q.get('speaker') or b['name'];lf=font(int(min(W,H)*.028))
  for i,line in enumerate(wrap(d,label,lf,width)[:2]):d.text((pad,int(H*.86)+i*int(min(W,H)*.035)),line,font=lf,fill=fg)
  d.text((pad,int(H*.94)),b['name'],font=font(int(min(W,H)*.022)),fill=accent)
  dest=out/f'{name}-{style}-{a.size}.png'
  with dest.open('xb') as handle:im.save(handle,format='PNG')
