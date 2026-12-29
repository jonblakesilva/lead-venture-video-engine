import argparse,json,subprocess
from pathlib import Path
from clean_cuts import snap_start,snap_end
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('plan');p.add_argument('output');p.add_argument('--no-snap',action='store_true',help='Cut exactly at the plan times instead of the nearest silence');a=p.parse_args()
plan=json.loads(Path(a.plan).read_text())
if plan.get('approved') is not True: raise SystemExit('Set approved=true after reviewing cuts')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',a.input],text=True))
cursor=planned=0;keep=[]
has_audio=bool(subprocess.check_output(['ffprobe','-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',a.input],text=True).strip())
# Cuts from bad_takes.py carry their own approved flag; only approved ones are applied.
for c in sorted((c for c in plan['cuts'] if c.get('approved',True) is True),key=lambda x:x['start']):
 s,e=float(c['start']),float(c['end'])
 if not planned<=s<e<=duration:raise SystemExit('Invalid or overlapping cut')
 planned=e
 if has_audio and not a.no_snap:
  # The removed range starts where kept footage ends, and ends where the next kept footage starts.
  s2,e2=(snap_end(a.input,s) if s>0 else s),(snap_start(a.input,e) if e<duration else e)
  if s2<e2<=duration:s,e=s2,e2
 s=max(s,cursor)  # snapping may nudge neighbouring cuts into each other
 if e<=s:continue
 if s>cursor:keep.append((cursor,s))
 cursor=e
if cursor<duration:keep.append((cursor,duration))
if not keep:raise SystemExit('No footage remains')
if Path(a.input).resolve()==Path(a.output).resolve():raise SystemExit('Output must differ from input')
filters=[]
for i,(s,e) in enumerate(keep):
 filters.append(f'[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]')
 if has_audio:filters.append(f'[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS,afade=t=in:d={min(.008,(e-s)/4):.4f},afade=t=out:st={max(0,e-s-.008):.4f}:d=0.008[a{i}]')
filters.append(''.join(f'[v{i}]'+(f'[a{i}]' if has_audio else '') for i in range(len(keep)))+f'concat=n={len(keep)}:v=1:a={int(has_audio)}[v]'+('[a]' if has_audio else ''))
subprocess.run(['ffmpeg','-n','-i',a.input,'-filter_complex',';'.join(filters),'-map','[v]']+(['-map','[a]','-c:a','aac'] if has_audio else [])+['-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',a.output],check=True)
print(f'Removed {duration-sum(e-s for s,e in keep):.2f}s in {len(keep)} kept segments.')
print('Re-transcribe the edited output before rendering captions.')
