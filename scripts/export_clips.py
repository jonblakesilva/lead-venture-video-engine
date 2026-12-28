import argparse,json,re,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('plan');p.add_argument('output_dir');a=p.parse_args()
out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',a.input],text=True))
clips=json.loads(Path(a.plan).read_text())['candidates']
for c in clips:
 if c.get('approved') is not True:continue
 name=c['id'];s=float(c['start']);e=float(c['end'])
 if not re.fullmatch(r'[a-zA-Z0-9_-]+',name) or not 0<=s<e<=duration:raise SystemExit('Invalid clip')
 subprocess.run(['ffmpeg','-n','-ss',str(s),'-i',a.input,'-t',str(e-s),'-map','0:v:0','-map','0:a:0?','-c:v','libx264','-c:a','aac',str(out/(name+'.mp4'))],check=True)
