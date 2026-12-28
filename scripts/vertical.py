"""Local vertical short renderer. Source and transcript share the same timeline."""
import argparse
import json
import math
from pathlib import Path
import subprocess

from PIL import ImageColor
from letter import readable


def clean(text):
    if not isinstance(text, str) or any(c in text for c in '{}\\<>'):
        raise ValueError('Use plain text without markup')
    text = ' '.join(text.split())
    if not text or len(text) > 120:
        raise ValueError('Expected 1–120 characters per timestamp')
    return text


def segment(words):
    """Minimize short flashes and awkward breaks across the entire transcript."""
    costs = [0] + [math.inf]*len(words)
    starts = [0]*(len(words)+1)
    weak = {'a','an','the','your','to','or','and','that','of','for','with','as','next'}
    for end in range(1,len(words)+1):
        last = words[end-1]
        for start in range(end-1,max(-1,end-11),-1):
            first = words[start]
            length = last['end']-first['start']
            text = ' '.join(w['text'] for w in words[start:end])
            if start<end-1:
                following = words[start+1]
                if (following['start']-first['end']>.38 or length>2.8 or len(text)>43
                        or first['text'].endswith(('.', '?', '!'))):
                    break
            penalty = 2 + (length-1.65)**2 + 20*max(0,.85-length)**2
            if last['text'].lower() in weak:
                penalty += 5
            if end<len(words) and not last['text'].endswith(('.', '?', '!', ',', '…')):
                penalty += 1.5
            if costs[start]+penalty < costs[end]:
                costs[end] = costs[start]+penalty
                starts[end] = start
    groups = []
    end = len(words)
    while end:
        groups.append(words[starts[end]:end])
        end = starts[end]
    return groups[::-1]


def captions(words, duration):
    if not words:
        raise ValueError('No timed words')
    group = []
    previous = 0
    for word in words:
        start, end = word['start'], word['end']
        if previous - start < 1e-6 and start < previous:
            start = previous
        if not previous <= start < end <= duration + .05 or start >= duration:
            raise ValueError('Check transcript order, overlap and duration')
        text = clean(word['text'])
        group.append(dict(start=start, end=min(end,duration), text=text))
        previous = end
    groups = segment(group)
    result = []
    for i, group in enumerate(groups):
        start = group[0]['start']
        limit = groups[i+1][0]['start'] if i+1 < len(groups) else duration
        end = min(limit, group[-1]['end']+.12)
        if round(end*100) <= round(start*100):
            raise ValueError('Caption shorter than one centisecond')
        result.append(dict(start=start, end=round(end,4), words=group,
                           text=' '.join(w['text'] for w in group)))
    return result


def stamp(time, srt=False):
    unit = 1000 if srt else 100
    seconds, fraction = divmod(round(time*unit),unit)
    minutes, seconds = divmod(seconds,60)
    hours, minutes = divmod(minutes,60)
    if srt:
        return f'{hours:02}:{minutes:02}:{seconds:02},{fraction:03}'
    return f'{hours}:{minutes:02}:{seconds:02}.{fraction:02}'


def color(hexcode):
    r,g,b = ImageColor.getrgb(hexcode)
    return f'{{\\c&H{b:02X}{g:02X}{r:02X}&}}'


def layout(text):
    from PIL import ImageFont
    # libass sizes by font height, so measuring at the full em gives extra padding.
    font = ImageFont.truetype('DejaVuSans-Bold.ttf',64)
    parts = text.split()
    options = [[text]] if font.getlength(text) < 815 else [
        [' '.join(parts[:i]), ' '.join(parts[i:])] for i in range(1,len(parts))]
    if not options:
        options = [[text]]
    width = lambda rows: max(font.getlength(row) for row in rows)
    rows = min(options,key=width)
    size = min(73, math.floor(64*825/width(rows)))
    if size < 46:
        raise ValueError('Shorten this caption: '+text)
    return rows, size


def subtitles(scenes, brand, duration, marked=False):
    bg = brand['colors']['background']
    accent = color(readable(bg,brand['colors']['accent']))
    ink = color(readable(bg,brand['colors']['foreground']))
    label = clean(brand['name']).upper()
    if len(label)>20:
        raise ValueError('Use a shorter brand label')
    lines = ["""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Main,DejaVu Sans,70,&H00FFFFFF,&H00FFFFFF,&H00171009,&H80000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"""]
    def event(a,b,content,layer=0):
        lines.append(f'Dialogue: {layer},{stamp(a)},{stamp(b)},Main,,0,0,0,,{content}')
    def panel(a,b,x,y,w,h,fill):
        event(a,b,rf'{{\pos({x},{y})\p1}}'+fill+f'm 0 0 l {w} 0 {w} {h} 0 {h}')
    offset = 126 if marked else 0
    if marked:
        panel(0,duration,143,175,126,76,color('#ffffff'))
    width = 56+len(label)*27
    panel(0,duration,80+offset+width//2,175,width,76,color(bg))
    event(0,duration,rf'{{\pos({80+offset+width//2},175)\fs36\fsp2}}'+accent+label,1)
    for scene in scenes:
        a,b = scene['start'], scene['end']
        rows,size = layout(scene['text'])
        h = 58+76*len(rows)
        y = 1505-h//2
        panel(a,b,518,y,890,h,color(bg))
        panel(a,b,518,y+h//2,890,6,accent)
        for i,word in enumerate(scene['words']):
            t = word['start']
            stop = scene['words'][i+1]['start'] if i+1<len(scene['words']) else b
            active = [k==i for k,w in enumerate(scene['words']) for _ in w['text'].split()]
            tokens = iter(active)
            body = r'\N'.join(' '.join((accent if next(tokens) else ink)+s for s in row.split())
                              for row in rows)
            motion = rf'\move(518,{y+13},518,{y},0,100)' if not i and stop-t>=.1 else rf'\pos(518,{y})'
            event(t,stop,rf'{{{motion}\fs{size}}}'+body,1)
    return '\n'.join(lines)+'\n'


def probe(video):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                                               '-show_format','-of','json',video]))


def render(video, transcript, folder, brand, track=False, mark=None):
    video = video.resolve(strict=True)
    source = probe(video)
    stream = next(s for s in source['streams'] if s['codec_type']=='video')
    duration = float(stream.get('duration') or source['format']['duration'])
    scenes = captions(transcript['words'], duration)
    ass = subtitles(scenes,brand,duration,mark is not None)
    folder.mkdir(parents=True)
    (folder/'captions.ass').write_text(ass)
    (folder/'captions.srt').write_text(''.join(
        f"{i}\n{stamp(s['start'],True)} --> {stamp(s['end'],True)}\n{s['text']}\n\n"
        for i,s in enumerate(scenes,1)))
    focus = []
    filters = ['scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2']
    crop = 'crop=1080:1920'
    if track:
        from assist import track as faces
        focus = list(faces(video))
        width,height = stream['width'],stream['height']
        if any(abs(s.get('rotation',0))==90 for s in stream.get('side_data_list',[])):
            width,height = height,width
        scaled = math.ceil(width*1920/height/2)*2
        if scaled>1080 and focus:
            commands = []
            for i, point in enumerate(focus):
                window = focus[max(0,i-2):i+3]
                center = sum(p['x'] for p in window)/len(window)
                x = round(max(0,min(scaled-1080,scaled*center/100-540)))
                commands.append(f"{point['time']} crop x {x};")
            (folder/'focus.txt').write_text('\n'.join(commands))
            filters.append('sendcmd=f=focus.txt')
    filters += [crop,'setsar=1','fps=30','eq=contrast=1.025:saturation=1.045','ass=captions.ass']
    (folder/'timeline.json').write_text(json.dumps(dict(scenes=scenes,focusTrack=focus),indent=2))
    cmd = ['ffmpeg','-nostdin','-loglevel','error','-i',video]
    if mark:
        from PIL import Image
        with Image.open(mark) as image:
            if image.format!='PNG' or image.width>4096 or image.height>4096:
                raise ValueError('Use a PNG mark up to 4096 pixels per side')
            image.thumbnail((108,62))
            image.convert('RGBA').save(folder/'mark.png')
        graph = '[0:v]'+','.join(filters)+'[base];[base][1:v]overlay=143-w/2:175-h/2[v]'
        cmd += ['-i','mark.png','-filter_complex',graph,'-map','[v]']
    else:
        cmd += ['-map','0:v:0','-vf',','.join(filters)]
    cmd += ['-map','0:a:0?', '-map_metadata','-1','-af','highpass=f=85',
            '-c:v','libx264','-threads','5','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
            '-c:a','aac','-b:a','192k','-movflags','+faststart','short.mp4']
    subprocess.run(cmd,cwd=folder,check=True)
    output = probe(folder/'short.mp4')
    picture = next(s for s in output['streams'] if s['codec_type']=='video')
    audio = lambda meta: any(s['codec_type']=='audio' for s in meta['streams'])
    if ((picture['width'],picture['height'])!=(1080,1920) or audio(source)!=audio(output)
            or abs(float(picture['duration'])-duration)>.1):
        raise ValueError('Review dimensions, duration and audio')
    page = Path(__file__).with_name('short-review.html').read_text()
    (folder/'review.html').write_text(page.replace('SCENE_DATA', json.dumps(scenes).replace('<',r'\u003c')))


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('video',type=Path)
    p.add_argument('transcript',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--brand',type=Path,default=Path('profiles/lead-venture.example.json'))
    p.add_argument('--track',action='store_true')
    p.add_argument('--mark',type=Path)
    a = p.parse_args()
    render(a.video,json.loads(a.transcript.read_text()),a.folder,json.loads(a.brand.read_text()),a.track,a.mark)
