import argparse,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('image');p.add_argument('output');p.add_argument('--audio');p.add_argument('--seconds',type=float,default=8);a=p.parse_args()
if not 1<=a.seconds<=120:p.error('Duration must be 1 to 120 seconds')
cmd=['ffmpeg','-n','-loop','1','-i',a.image]
if a.audio:
 cmd+=['-i',a.audio,'-filter_complex','[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[bg];[1:a]showwaves=s=900x180:mode=line:colors=white,format=rgba[w];[bg][w]overlay=(W-w)/2:H-h-100[v]','-map','[v]','-map','1:a','-c:a','aac','-shortest']
else:
 cmd+=['-vf','scale=2160:3840:force_original_aspect_ratio=decrease,pad=2160:3840:(ow-iw)/2:(oh-ih)/2,zoompan=z=min(zoom+0.0005\\,1.08):x=iw/2-iw/zoom/2:y=ih/2-ih/zoom/2:d=1:s=1080x1920:fps=30']
cmd+=['-t',str(a.seconds),'-r','30','-c:v','libx264','-pix_fmt','yuv420p',a.output];subprocess.run(cmd,check=True)
