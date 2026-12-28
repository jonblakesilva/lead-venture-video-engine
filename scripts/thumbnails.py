import argparse,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('output');p.add_argument('--times',type=float,nargs='+',required=True);a=p.parse_args()
out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
for i,t in enumerate(a.times):
 if t<0:raise ValueError('Negative timestamp')
 subprocess.run(['ffmpeg','-n','-ss',str(t),'-i',a.video,'-frames:v','1','-vf','scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2',str(out/f'thumbnail-{i+1:02d}.jpg')],check=True)
