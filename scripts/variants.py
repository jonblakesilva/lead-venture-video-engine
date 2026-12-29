"""Three styling presets of one short: educational, energy and premium. Same cut, same words.

  python scripts/variants.py clip-props.json out/jobs --count 3     prepares render jobs (see docs/VARIATIONS.md)

scripts/run.py --variations 3 uses preset() to render each picked short in all three.
"""
import argparse,json,re,copy
from pathlib import Path
STYLES=['educational','energy','premium']
def preset(props,style):
 """A copy of Short props in one preset. Educational uses the split layout when there are graphics; the others stay full screen."""
 if style not in STYLES:raise ValueError('Unknown variation: '+str(style))
 props=copy.deepcopy(props);props['style']=style
 props['layout']='split' if style=='educational' and props.get('visuals') else 'full'
 return props
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument('inputs',help='JSON array of named Short props');p.add_argument('output');p.add_argument('--count',type=int,default=3);a=p.parse_args(argv)
 if not 1<=a.count<=3:p.error('Choose 1 to 3 variations')
 jobs=[]
 for item in json.loads(Path(a.inputs).read_text()):
  name=item['name']
  if not re.fullmatch(r'[A-Za-z0-9_-]+',name):raise ValueError('Invalid clip name')
  for style in STYLES[:a.count]:
   props=preset(item['props'],style)
   edit=item.get('edits',{}).get(style)
   if edit is not None:
    if edit.get('approved') is not True or set(edit)-{'approved','visuals','layout','angles','focusTrack','focusX'}:
     raise ValueError('Review each visual edit and keep transcript and source unchanged')
    props.update({k:v for k,v in edit.items() if k!='approved'})
   jobs.append({'name':name+'-'+style,'composition':'Short','props':props})
 if len({j['name'] for j in jobs})!=len(jobs):raise ValueError('Duplicate job names')
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 for i in range(0,len(jobs),10):
  (out/f'jobs-{i//10+1:03d}.json').write_text(json.dumps(jobs[i:i+10],indent=2))
 print(f'{len(jobs)} render jobs prepared; review before rendering')
if __name__=='__main__':main()
