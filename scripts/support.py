"""Select reviewed local cutaways and draw short, transcript-linked motion cards."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageOps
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


def frames(file, count):
    if file.suffix.lower() in STILLS:
        with Image.open(file) as src:
            still = ImageOps.fit(ImageOps.exif_transpose(src).convert('RGBA'),(896,258))
        for _ in range(count):
            yield still.copy()
        return
    cmd = ['ffmpeg','-v','error','-nostdin','-i',file,'-an','-vf',
           'fps=30,scale=896:258:force_original_aspect_ratio=increase,crop=896:258',
           '-frames:v',str(count),'-f','rawvideo','-pix_fmt','rgba','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        for _ in range(count):
            pixels = proc.stdout.read(896*258*4)
            if len(pixels)!=896*258*4:
                raise ValueError('Selected clip too short or unreadable')
            yield Image.frombytes('RGBA',(896,258),pixels)
        if proc.wait():
            raise ValueError('Unable to decode asset')


def render(video, data, files, brand, target, preview):
    if not preview and data.get('approved') is not True:
        raise ValueError('Review the visual plan before exporting')
    w = 540 if preview else 1080
    graph = (f'[0:v]fps=30,scale={w}:{w*16//9}[base];'
             f'[1:v]scale={896*w//1080}:{258*w//1080}[card];'
             f'[base][card]overlay={80*w//1080}:{274*w//1080}:eof_action=pass[out]')
    cmd = ['ffmpeg','-v','error','-n','-i',video,'-f','rawvideo','-pix_fmt','rgba',
           '-s','896x258','-r','30','-i','-','-filter_complex',graph,'-map','[out]',
           '-map','0:a:0?','-map_metadata','-1','-c:a','copy','-c:v','libx264','-threads','4',
           '-pix_fmt','yuv420p','-preset','veryfast','-crf','20' if preview else '17',
           '-movflags','+faststart',target]
    if target.exists():
        raise FileExistsError(target)
    blank = bytes(896*258*4)
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        cursor = 0
        for scene in data['scenes']:
            start,end = [round(scene[k]*30) for k in ('start','end')]
            for _ in range(cursor,start):
                encoder.stdin.write(blank)
            source = frames(files[scene['path']],end-start) if scene['kind']=='asset' else None
            for i in range(end-start):
                img = next(source) if source else draw_card(scene,i/30,brand)
                fade = min(1,(i+1)/6,(end-start-i)/5)
                if fade<1:
                    img.putalpha(img.getchannel('A').point(lambda alpha: round(alpha*fade)))
                encoder.stdin.write(img.tobytes())
            if source is not None:
                # Exhaust the generator so FFmpeg exits before starting another clip.
                next(source,None)
            cursor = end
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
        proposal = plan(data,assets,duration,rules)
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
