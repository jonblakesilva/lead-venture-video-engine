import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('plan');p.add_argument('output');a=p.parse_args()
plan=json.loads(Path(a.plan).read_text())
if plan.get('approved') is not True: raise SystemExit('Set approved=true after reviewing cuts')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',a.input],text=True))
cursor=0;keep=[]
for c in sorted(plan['cuts'],key=lambda x:x['start']):
 s,e=float(c['start']),float(c['end'])
 if not cursor<=s<e<=duration:raise SystemExit('Invalid or overlapping cut')
 if s>cursor:keep.append((cursor,s))
 cursor=e
if cursor<duration:keep.append((cursor,duration))
if not keep:raise SystemExit('No footage remains')
if Path(a.input).resolve()==Path(a.output).resolve():raise SystemExit('Output must differ from input')
filters=[]
for i,(s,e) in enumerate(keep):
 filters.extend([f'[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]',f'[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]'])
filters.append(''.join(f'[v{i}][a{i}]' for i in range(len(keep)))+f'concat=n={len(keep)}:v=1:a=1[v][a]')
subprocess.run(['ffmpeg','-n','-i',a.input,'-filter_complex',';'.join(filters),'-map','[v]','-map','[a]','-c:v','libx264','-c:a','aac',a.output],check=True)
print('Re-transcribe the edited output before rendering captions.')
