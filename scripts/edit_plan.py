import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('transcript');p.add_argument('output');p.add_argument('--gap',type=float,default=.8);a=p.parse_args()
words=json.loads(Path(a.transcript).read_text())['words']; cuts=[]
for left,right in zip(words,words[1:]):
 start=left['end']+.15;end=right['start']-.15
 if end-start>=a.gap:cuts.append({'start':round(start,3),'end':round(end,3),'reason':'candidate silence'})
Path(a.output).write_text(json.dumps({'review_required':True,'approved':False,'cuts':cuts},indent=2))
