"""Build props for the LongHD or Long4K composition. Optionally add an approved multicamera plan."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('video');p.add_argument('transcript');p.add_argument('brand');p.add_argument('output')
p.add_argument('--multicam',help='Approved plan from multicam.py');p.add_argument('--audio',help='Mixed audio file under public/ to use instead of angle 0');a=p.parse_args()
video=Path(a.video).resolve();public=Path('public').resolve()
if not video.is_relative_to(public):raise SystemExit('Place footage in public/')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],text=True))
b=json.loads(Path(a.brand).read_text());words=json.loads(Path(a.transcript).read_text())['words']
props={'video':video.relative_to(public).as_posix(),'durationSeconds':duration,'words':words,'brand':{'name':b['name'],**b['colors']},'chapters':[],'overlays':[],'music':'','musicVolume':.08,'captions':False}
if a.multicam:
 plan=json.loads(Path(a.multicam).read_text())
 if plan.get('approved') is not True:raise SystemExit('Review the multicamera plan and set approved=true')
 if plan['angles'][0]!=props['video']:raise SystemExit('The first angle in the plan must be the main video')
 for angle in plan['angles']:
  if not (public/angle).resolve().is_relative_to(public) or not (public/angle).is_file():raise SystemExit('Missing angle: '+angle)
 if any(not 0<=int(c['angle'])<len(plan['angles']) or float(c['start'])<0 for c in plan['cuts']):raise SystemExit('Invalid cut in plan')
 props['angles']=plan['angles'][1:];props['cuts']=[{'start':float(c['start']),'angle':int(c['angle'])} for c in plan['cuts']]
 props['durationSeconds']=min(duration,float(plan.get('durationSeconds',duration)))
if a.audio:
 audio=Path(a.audio).resolve()
 if not audio.is_relative_to(public) or not audio.is_file():raise SystemExit('Put the audio file under public/')
 props['audio']=audio.relative_to(public).as_posix()
Path(a.output).write_text(json.dumps(props,indent=2))
