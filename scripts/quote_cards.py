"""Render approved transcript quotes as SVG cards using only the standard library."""
import argparse,json,re,textwrap,html
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('brand');p.add_argument('output');p.add_argument('--count',type=int,choices=[1,2,3],default=3);a=p.parse_args()
brand=json.loads(Path(a.brand).read_text());out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
colors=brand['colors']
for color in colors.values():
 if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):raise ValueError('Expected hex brand colors')
esc=html.escape
for q in json.loads(Path(a.plan).read_text())['quotes']:
 if q.get('approved') is not True:continue
 name=q['id'];quote=q['quote'].strip()
 if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or not quote or len(quote)>280:raise ValueError('Invalid quote')
 if quote not in q['source_excerpt']:raise ValueError('Quote must match source excerpt')
 for style in ['bold','minimal','premium'][:a.count]:
  bg,fg,accent=(colors['background'],colors['foreground'],colors['accent']) if style!='minimal' else ('#f4f1e9','#171717','#555555')
  size=64 if style=='bold' else 54
  lines=textwrap.wrap(quote,width=24 if size==64 else 29)
  if len(lines)>12:raise ValueError('Quote too long for card')
  y=675-(len(lines)-1)*size*.65
  body=''.join(f'<text x="90" y="{y+i*size*1.3}" font-size="{size}" font-weight="{"700" if style=="bold" else "500"}" fill="{fg}">{esc(line)}</text>' for i,line in enumerate(lines))
  svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350"><rect width="1080" height="1350" fill="{bg}"/><g font-family="Arial,sans-serif"><text x="90" y="230" font-size="180" fill="{accent}">“</text>{body}<rect x="90" y="1120" width="90" height="8" fill="{accent}"/><text x="90" y="1190" font-size="32" fill="{fg}">{esc(q.get("speaker") or brand["name"])}</text><text x="90" y="1240" font-size="24" fill="{fg}">{esc(brand["name"])}</text></g></svg>'
  with (out/f'{name}-{style}.svg').open('x',encoding='utf-8') as f:f.write(svg)
