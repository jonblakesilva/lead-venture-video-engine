import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('folder');a=p.parse_args();out=Path(a.folder);out.mkdir(parents=True,exist_ok=True)
meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',a.video],text=True))
v=next(s for s in meta['streams'] if s['codec_type']=='video')
report={'vertical_1080p':v['width']==1080 and v['height']==1920,'has_audio':any(s['codec_type']=='audio' for s in meta['streams']),'human_visual_review_required':True}
(out/'report.json').write_text(json.dumps(report,indent=2))
subprocess.run(['ffmpeg','-n','-i',a.video,'-vf','select=not(mod(n\\,60)),scale=270:-1','-fps_mode','vfr',str(out/'frame-%04d.jpg')],check=True)
