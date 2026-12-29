"""Build props for the Short, Square or Landscape composition from a clip, its transcript and a brand profile."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('video');p.add_argument('transcript');p.add_argument('brand');p.add_argument('output')
p.add_argument('--layout',choices=['split','full','blur'],default='full');p.add_argument('--focus-x',type=float,default=50)
p.add_argument('--style',choices=['educational','energy','premium'],default='educational')
p.add_argument('--focus',help='Keyframes from track_speaker.py');a=p.parse_args()
video=Path(a.video).resolve();public=Path('public').resolve()
if not video.is_relative_to(public):raise SystemExit('Put footage under public/')
if not 0<=a.focus_x<=100:raise SystemExit('--focus-x is a percentage from 0 to 100')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],text=True))
size=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0:s=x',str(video)],text=True).strip().split('x')
b=json.loads(Path(a.brand).read_text());words=json.loads(Path(a.transcript).read_text())['words']
props={'video':video.relative_to(public).as_posix(),'durationSeconds':duration,'words':words,'brand':{'name':b['name'],**b['colors']},'visuals':[],'layout':a.layout,'focusX':a.focus_x,'style':a.style,'sourceAspect':round(int(size[0])/int(size[1]),4)}
if a.focus:props['focus']=json.loads(Path(a.focus).read_text())['focus']
Path(a.output).write_text(json.dumps(props,indent=2))
