import argparse,json,re,subprocess
from pathlib import Path
from clean_cuts import snap_start,snap_end,ending,last_word_before
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('plan');p.add_argument('output_dir');p.add_argument('--transcript',help='Transcript of the input, to check that clips end on a finished sentence');p.add_argument('--no-snap',action='store_true');a=p.parse_args()
out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',a.input],text=True))
words=json.loads(Path(a.transcript).read_text())['words'] if a.transcript else []
has_audio=bool(subprocess.check_output(['ffprobe','-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',a.input],text=True).strip())
clips=json.loads(Path(a.plan).read_text())['candidates']
for c in clips:
 if c.get('approved') is not True:continue
 name=c['id'];s=float(c['start']);e=float(c['end'])
 if not re.fullmatch(r'[a-zA-Z0-9_-]+',name) or not 0<=s<e<=duration:raise SystemExit('Invalid clip')
 last=last_word_before(words,e) if words else None
 if last is not None:
  check=ending(words,last)
  if not check['complete']:print(f"WARNING {name} may cut the speaker off: {check['reason']}")
 if has_audio and not a.no_snap:
  after=float(words[last+1]['start']) if last is not None and last+1<len(words) else None
  s2,e2=(snap_start(a.input,s) if s>0 else s),min(duration,snap_end(a.input,e,max(e,after) if after is not None else None))
  if 0<=s2<e2:s,e=s2,e2
 subprocess.run(['ffmpeg','-v','error','-n','-ss',str(s),'-i',a.input,'-t',str(e-s),'-map','0:v:0','-map','0:a:0?','-c:v','libx264','-crf','17','-c:a','aac','-b:a','256k',str(out/(name+'.mp4'))],check=True)
