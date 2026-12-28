import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('transcript');p.add_argument('brand');p.add_argument('output');p.add_argument('--layout',choices=['split','full'],default='full');p.add_argument('--focus-x',type=float,default=50);a=p.parse_args()
video=Path(a.video).resolve();public=Path('public').resolve()
if not video.is_relative_to(public):raise SystemExit('Put footage under public/')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],text=True))
b=json.loads(Path(a.brand).read_text());words=json.loads(Path(a.transcript).read_text())['words']
props={'video':video.relative_to(public).as_posix(),'durationSeconds':duration,'words':words,'brand':{'name':b['name'],**b['colors']},'visuals':[],'layout':a.layout,'focusX':a.focus_x}
Path(a.output).write_text(json.dumps(props,indent=2))
