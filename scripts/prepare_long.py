import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('transcript');p.add_argument('brand');p.add_argument('output');a=p.parse_args()
video=Path(a.video).resolve();public=Path('public').resolve()
if not video.is_relative_to(public):raise SystemExit('Place footage in public/')
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],text=True))
b=json.loads(Path(a.brand).read_text());words=json.loads(Path(a.transcript).read_text())['words']
Path(a.output).write_text(json.dumps({'video':video.relative_to(public).as_posix(),'durationSeconds':duration,'words':words,'brand':{'name':b['name'],**b['colors']},'chapters':[],'overlays':[],'music':'','musicVolume':.08,'captions':False},indent=2))
