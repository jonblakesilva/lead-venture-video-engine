import argparse,json
from pathlib import Path
import cv2
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('output');p.add_argument('--interval',type=float,default=2);p.add_argument('--limit',type=int,default=30);a=p.parse_args()
if a.interval<=0 or a.limit<1:p.error('Positive interval and limit required')
out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
cap=cv2.VideoCapture(a.video);fps=cap.get(cv2.CAP_PROP_FPS);frames=cap.get(cv2.CAP_PROP_FRAME_COUNT)
if not cap.isOpened() or fps<=0:raise ValueError('Cannot open video')
det=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml');rows=[];t=0
if det.empty():raise SystemExit('OpenCV face detector files are missing. Install the pinned version: pip install -r requirements-media.txt')
while t<frames/fps and len(rows)<a.limit:
 cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,im=cap.read()
 if not ok:break
 faces=det.detectMultiScale(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),1.1,5,minSize=(64,64))
 if len(faces):
  x,y,w,h=map(int,max(faces,key=lambda r:r[2]*r[3]));pad=int(max(w,h)*.65);crop=im[max(0,y-pad):min(im.shape[0],y+h+pad),max(0,x-pad):min(im.shape[1],x+w+pad)]
  name=f'face-{len(rows)+1:03d}.jpg'
  if not cv2.imwrite(str(out/name),crop):raise IOError(name)
  rows.append({'file':name,'seconds':t,'approved':False})
 t+=a.interval
cap.release();(out/'candidates.json').write_text(json.dumps(rows,indent=2))
