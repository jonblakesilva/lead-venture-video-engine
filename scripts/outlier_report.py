import argparse,json,statistics,math
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('input');a=p.parse_args()
rows=json.loads(Path(a.input).read_text());out=[]
for r in rows:
 peers=[x['likes']+x['comments'] for x in rows if x['creator']==r['creator'] and x['id']!=r['id'] and x.get('comparable') is True]
 if len(peers)<6 or r.get('comparable') is not True:continue
 baseline=statistics.median(peers)
 if baseline>0:out.append({'id':r['id'],'creator':r['creator'],'ratio':round((r['likes']+r['comments'])/baseline,2),'baseline':baseline,'peer_count':len(peers)})
print(json.dumps(sorted(out,key=lambda x:x['ratio'],reverse=True),indent=2))
