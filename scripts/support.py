"""Select reviewed local cutaways and draw short, transcript-linked motion cards."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont
from letter import readable
from vertical import probe

ROOT = Path(__file__).resolve().parents[1]
BUILTINS = [
    dict(kind='network',tags=['referrals','referral'],label='Referrals',kicker='THE QUESTION'),
    dict(kind='check',tags=['done with the job','done with a job','job is complete'],
         label='Job complete',kicker='TIMING'),
    dict(kind='connect',tags=['introduction','introductions'],label='Introduction',kicker='THE ASK'),
]
STILLS = {'.jpg','.jpeg','.webp','.png'}


def tokens(text):
    return re.findall(r"[^\W_]+",text.casefold())


def approved(asset):
    return asset.get('approved') is True and all(
        isinstance(asset.get(k),str) and asset[k].strip().casefold() not in
        {'','unknown','review required','pending'} for k in ('license','source','path'))


def local(asset, root):
    if not approved(asset):
        raise ValueError('Review asset rights first')
    file = (root/asset['path']).resolve(strict=True)
    if (not file.is_relative_to(root.resolve()) or not file.is_file()
            or file.suffix.lower() not in STILLS | {'.mp4','.mov','.m4v'}):
        raise ValueError('Use a supported file inside the asset folder')
    return file


def plan(timeline, assets, duration, cards=None):
    words = [w for s in timeline['scenes'] for w in s['words']]
    sequence = [(token,w) for w in words for token in tokens(w['text'])]
    text = [t for t,w in sequence]
    options = []
    scene_ends = {id(w):s['end'] for s in timeline['scenes'] for w in s['words']}
    library = BUILTINS if cards is None else cards
    for i,asset in enumerate(assets+library):
        custom = i<len(assets)
        if not custom and asset.get('kind') not in {c['kind'] for c in BUILTINS}:
            raise ValueError('Use a supported motion card kind')
        if custom and not approved(asset):
            continue
        tags = asset.get('tags',[])
        if not isinstance(tags,list):
            raise ValueError('Use a list of descriptive tags')
        for tag in tags:
            phrase = tokens(tag)
            if not phrase:
                continue
            for j,t in enumerate(text):
                if t!=phrase[0] or text[j:j+len(phrase)]!=phrase:
                    continue
                match = [w for _,w in sequence[j:j+len(phrase)]]
                if any(b['start']-a['end']>.52 for a,b in zip(match,match[1:])):
                    continue
                center = (match[0]['start']+match[-1]['end'])/2
                start = max(0,center-1.04)
                end = min(duration,center+1.18)
                boundary = scene_ends[id(match[-1])]
                if boundary-start>=1.55:
                    end = min(end,boundary)
                if end-start<1.25:
                    continue
                event = dict(start=round(start,3),end=round(end,3),
                             evidence=' '.join(w['text'] for w in match),tag=tag)
                if custom:
                    event.update(kind='asset',path=asset['path'])
                else:
                    event.update(kind=asset['kind'],label=asset['label'],kicker=asset['kicker'])
                options.append((not custom,-len(phrase),start,i,event))
    used, scenes = set(), []
    for _,_,_,i,event in sorted(options,key=lambda row:row[:4]):
        key = event.get('path',i)
        if key in used or any(event['start']<s['end']+.35 and s['start']<event['end']+.35
                              for s in scenes):
            continue
        scenes.append(event)
        used.add(key)
        if len(scenes)>=min(24,max(1,math.ceil(duration/4))):
            break
    return dict(approved=False,duration=duration,scenes=sorted(scenes,key=lambda s:s['start']))


def validate(data, duration, assets, root):
    if not data['scenes']:
        raise ValueError('No visual matches. Supply more relevant approved tags.')
    if abs(data['duration']-duration)>.05:
        raise ValueError('Video duration changed')
    last = 0
    files = {}
    manifest = {a['path']:a for a in assets if approved(a)}
    for scene in data['scenes']:
        a,b = scene['start'],scene['end']
        if not last<=a<b<=duration+.001 or not .5<=b-a<=8:
            raise ValueError('Check visual order, duration and overlaps')
        last = b
        if scene['kind']=='asset':
            asset = manifest.get(scene['path'])
            if not asset or scene['tag'] not in asset['tags']:
                raise ValueError('Asset no longer approved for this tag')
            files[asset['path']] = local(asset,root)
        elif scene['kind'] not in {x['kind'] for x in BUILTINS}:
            raise ValueError('Unknown graphic')
    return files


def draw_card(scene, elapsed, brand):
    image = Image.new('RGBA',(896,258))
    d = ImageDraw.Draw(image)
    c = brand['colors']
    bg = c['background']
    ink = readable(bg,c['foreground'])
    accent = readable(bg,c['accent'])
    d.rounded_rectangle((0,0,895,257),radius=36,fill=bg)
    p = min(1,elapsed/.72)
    d.line((66,207,66+round(210*p),207),accent,6)
    for key,y,size,color in [('kicker',62,28,accent),('label',135,75,ink)]:
        value = scene[key]
        for n in range(size,23,-1):
            font = ImageFont.truetype('DejaVuSans-Bold.ttf',n)
            if d.textlength(value,font=font)<=500:
                break
        else:
            raise ValueError('Shorten visual text')
        d.text((62,y),value,font=font,anchor='lm',fill=color)
    def node(x,y,r):
        d.ellipse((x-r,y-r,x+r,y+r),fill=accent)
        d.ellipse((x-r*.26,y-r*.57,x+r*.26,y-r*.05),fill=bg)
        d.chord((x-r*.53,y,x+r*.53,y+r),180,360,fill=bg)
    if scene['kind']=='check':
        d.arc((634,36,818,220),-90,-90+round(360*p),accent,12)
        path = [(680,126),(714,161),(782,93)]
        for i in range(2):
            a,b = path[i:i+2]
            f = min(1,max(0,2*p-i))
            d.line([a,tuple(x+f*(y-x) for x,y in zip(a,b))],ink,15)
    elif scene['kind']=='network':
        for angle in (-90,30,150):
            rad = math.radians(angle)
            r = 92*(1-(1-p)**3)
            x,y = 730+math.cos(rad)*r,141+math.sin(rad)*r
            d.line((730,141,x,y),ink,5)
            node(x,y,26)
        node(730,141,35)
    else:
        node(630,130,45)
        node(824,130,45)
        x = 690+74*p
        d.line((690,130,x,130),ink,8)
        d.line([(x-18,111),(x,130),(x-18,149)],ink,8)
    return image


CARD = (896,258)
CUTAWAY = 1270   # B-roll fills the frame down to the captions
SLOTS = (274,226,1530)   # card heights to try, on a 1080x1920 frame


def face_boxes(video, start, end):
    """Faces seen during a cue as (top, bottom) on a 1080x1920 frame. None when detection is unavailable."""
    try:
        import cv2
        detector = cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    except (ImportError, AttributeError):
        return None
    cap = cv2.VideoCapture(str(video))
    boxes = []
    for k in range(5):
        cap.set(cv2.CAP_PROP_POS_MSEC, (start+(end-start)*(k+.5)/5)*1000)
        ok, image = cap.read()
        if not ok:
            continue
        gray = cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        for x,y,w,h in detector.detectMultiScale(gray,1.1,6,minSize=(gray.shape[1]//6,)*2):
            unit = 1920/gray.shape[0]
            # The detector stops at the eyebrows and chin, so leave room for hair.
            boxes.append(((y-h*.2)*unit,(y+h*1.08)*unit))
    cap.release()
    return boxes


def choose_slot(boxes):
    """First height where the card clears every face. Falls back to the slot with the least overlap."""
    def covered(y):
        return sum(max(0,min(y+CARD[1],b)-max(y,a)) for a,b in boxes)
    return min(SLOTS,key=lambda y:(covered(y)>0,covered(y),SLOTS.index(y)))


def place(data, video):
    for scene in data['scenes']:
        if scene['kind']!='asset' and 'y' not in scene:
            boxes = face_boxes(video,scene['start'],scene['end'])
            if boxes:
                scene['y'] = choose_slot(boxes)
    return data


def render(video, data, files, brand, target, preview):
    if not preview and data.get('approved') is not True:
        raise ValueError('Review the visual plan before exporting')
    if target.exists():
        raise FileExistsError(target)
    w = 540 if preview else 1080
    px = lambda v: v*w//1080//2*2
    cards = [s for s in data['scenes'] if s['kind']!='asset']
    cutaways = [s for s in data['scenes'] if s['kind']=='asset']
    cmd = ['ffmpeg','-v','error','-n','-i',video,'-f','rawvideo','-pix_fmt','rgba',
           '-s','896x258','-r','30','-i','-']
    y = '274'
    for s in cards:
        spot = s.get('y',274)
        if type(spot) not in (int,float) or not 0<=spot<=1920-CARD[1]:
            raise ValueError('Card position is outside the frame')
        y = f"if(between(t,{s['start']-.02},{s['end']+.02}),{spot},{y})"
    graph = [f'[0:v]fps=30,scale={w}:{w*16//9}[v0]']
    for i,s in enumerate(cutaways):
        file, length = files[s['path']], round((s['end']-s['start'])*30)/30
        if file.suffix.lower() in STILLS:
            cmd += ['-loop','1','-framerate','30','-t',str(length),'-i',file]
            # A slow push keeps a photo from looking frozen.
            move = f"scale={px(1080)*2}:-2,zoompan=z='1+0.06*on/{max(1,round(length*30))}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={px(1080)}x{px(CUTAWAY)}:fps=30"
            fit = f'scale={px(1080)*2}:{px(CUTAWAY)*2}:force_original_aspect_ratio=increase,crop={px(1080)*2}:{px(CUTAWAY)*2},{move}'
        else:
            meta = probe(file)
            if float(meta['format']['duration'])+.05<length:
                raise ValueError('Selected clip too short or unreadable')
            cmd += ['-t',str(length),'-i',file]
            fit = f'fps=30,scale={px(1080)}:{px(CUTAWAY)}:force_original_aspect_ratio=increase,crop={px(1080)}:{px(CUTAWAY)}'
        graph.append(f"[{i+2}:v]{fit},setsar=1,format=rgba,fade=in:d=0.15:alpha=1,fade=out:st={max(0,length-0.15)}:d=0.15:alpha=1,"
                     f"setpts=PTS-STARTPTS+{s['start']}/TB[a{i}]")
        graph.append(f"[v{i}][a{i}]overlay=0:0:eof_action=pass:enable='between(t,{s['start']},{s['end']})'[v{i+1}]")
    graph.append(f'[1:v]scale={896*w//1080}:{258*w//1080}[card]')
    graph.append(f"[v{len(cutaways)}][card]overlay=x={80*w//1080}:y='({y})*{w}/1080':eval=frame:eof_action=pass[out]")
    cmd += ['-filter_complex',';'.join(graph),'-map','[out]',
            '-map','0:a:0?','-map_metadata','-1','-c:a','copy','-c:v','libx264','-threads','4',
            '-pix_fmt','yuv420p','-preset','veryfast','-crf','20' if preview else '17',
            '-movflags','+faststart',target]
    blank = bytes(896*258*4)
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        cursor = 0
        for scene in cards:
            start,end = [round(scene[k]*30) for k in ('start','end')]
            for _ in range(cursor,start):
                encoder.stdin.write(blank)
            for i in range(end-start):
                img = draw_card(scene,i/30,brand)
                fade = min(1,(i+1)/6,(end-start-i)/5)
                if fade<1:
                    img.putalpha(img.getchannel('A').point(lambda alpha: round(alpha*fade)))
                encoder.stdin.write(img.tobytes())
            cursor = end
        encoder.stdin.write(blank)
        encoder.stdin.close()
        if encoder.wait():
            raise ValueError('Render failed')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['plan','preview','render'])
    p.add_argument('video',type=Path)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--assets',type=Path)
    p.add_argument('--cards',type=Path,help='Alternate motion card rules for planning')
    p.add_argument('--review',type=Path,help='Write a local visual cue editor with the preview')
    p.add_argument('--brand',type=Path,default=ROOT/'profiles/website.json')
    args = p.parse_args()
    if args.review and args.output.resolve().parent!=args.review.resolve().parent:
        p.error('Save the HTML beside its preview')
    if args.review and args.mode!='preview':
        p.error('--review requires preview mode')
    meta = probe(args.video)
    stream = next(s for s in meta['streams'] if s['codec_type']=='video')
    if stream['width']*16!=stream['height']*9:
        p.error('Use the vertical renderer first')
    duration = float(stream.get('duration') or meta['format']['duration'])
    assets = json.loads(args.assets.read_text()) if args.assets else []
    data = json.loads(args.input.read_text())
    if args.mode=='plan':
        rules = json.loads(args.cards.read_text()) if args.cards else None
        proposal = place(plan(data,assets,duration,rules),args.video)
        with args.output.open('x') as f:
            json.dump(proposal,f,indent=2)
    else:
        files = validate(data,duration,assets,ROOT/'public')
        render(args.video,data,files,json.loads(args.brand.read_text()),args.output,args.mode=='preview')

        if args.review:
            import html
            template = Path(__file__).with_name('visual-review.html').read_text()
            with args.review.open('x') as handle:
                handle.write(template.replace('LOCAL_VIDEO',html.escape(args.output.name,quote=True))
                             .replace('PLAN_DATA',json.dumps(data).replace('<',r'\u003c')))
