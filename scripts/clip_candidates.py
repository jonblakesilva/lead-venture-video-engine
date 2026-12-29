import argparse,json
from pathlib import Path
from clean_cuts import ending
from hooks import opening,score
p=argparse.ArgumentParser();p.add_argument('transcript');p.add_argument('output');p.add_argument('--min',type=float,default=25);p.add_argument('--max',type=float,default=60);a=p.parse_args()
if not 0<a.min<=a.max:raise SystemExit('Invalid duration bounds')
words=json.loads(Path(a.transcript).read_text())['words']; candidates=[];i=0
while i<len(words):
 start=float(words[i]['start']);j=i;ends=[]
 while j<len(words) and float(words[j]['end'])-start<=a.max:
  if float(words[j]['end'])-start>=a.min:ends.append(j)
  j+=1
 if not ends:
  i=max(i+1,j);continue
 punct=[k for k in ends if words[k]['text'].rstrip().endswith(('.','?','!'))]
 end=(punct or ends)[-1]
 text=' '.join(w['text'] for w in words[i:end+1])
 candidates.append({'id':f'clip-{len(candidates)+1:03d}','start':start,'end':float(words[end]['end']),'transcript':text,'ending':ending(words,end),'opening':score(opening(text)),'approved':False})
 i=end+1
Path(a.output).write_text(json.dumps({'candidates':candidates,'review_required':True},indent=2),encoding='utf-8')
