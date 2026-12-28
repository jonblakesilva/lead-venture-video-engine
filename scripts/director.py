"""Plan cuts from synchronized isolated microphones, keeping one master soundtrack."""
import argparse
from array import array
import json
import math
from pathlib import Path
import subprocess
import sys

from vertical import probe

STEP = .02
SAMPLES = 320


def measure(path, gain=0):
    import webrtcvad
    vad = webrtcvad.Vad(2)
    levels = []
    cmd = ['ffmpeg','-nostdin','-v','error','-i',path,'-map','0:a:0','-ac','1',
           '-af','aresample=16000:async=1:first_pts=0,highpass=f=120','-ar','16000','-f','s16le','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as process:
        while True:
            block = process.stdout.read(2*SAMPLES)
            if len(block)<2*SAMPLES:
                break
            level = -120
            if vad.is_speech(block,16000):
                pcm = array('h',block)
                if sys.byteorder!='little':
                    pcm.byteswap()
                power = sum(v*v for v in pcm)/SAMPLES
                level = 10*math.log10(max(power,1)/32768**2)+gain
            levels.append(level)
        if process.wait():
            raise ValueError('Cannot read microphone audio')
    return levels


def decide(tracks, duration):
    """Stay on the last camera during silence, short interruptions and close ties."""
    shots = [{'start':0.,'camera':0}]
    candidate = None
    since = 0
    for frame,levels in enumerate(zip(*tracks)):
        time = frame*STEP
        if time>=duration:
            break
        order = sorted(range(len(levels)),key=levels.__getitem__,reverse=True)
        leader = order[0]
        if (levels[leader]<-43 or (len(order)>1 and levels[leader]-levels[order[1]]<6)
                or leader==shots[-1]['camera']):
            candidate = None
            continue
        if leader!=candidate:
            since = frame
            candidate = leader
        if frame-since+1<12:
            continue
        start = round(since*STEP,3)
        if len(shots)==1 and start<.5:
            shots[0]['camera'] = leader
        else:
            start = max(start,shots[-1]['start']+1.2)
            if time<start or duration-start<.75:
                continue
            shots.append(dict(start=round(start,3),camera=leader))
        candidate = None
    return shots


def local(root, name):
    path = (root/name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Keep media in the project folder')
    return path


def inspect(config, root):
    cameras = config['cameras']
    if not 1<=len(cameras)<=6:
        raise ValueError('Use one to six synchronized cameras')
    media = [local(root,c['video']) for c in cameras]
    durations = []
    for i,path in enumerate(media):
        info = probe(path)
        if not i and not any(s['codec_type']=='audio' for s in info['streams']):
            raise ValueError('Camera zero must carry the master audio')
        video = next(s for s in info['streams'] if s['codec_type']=='video')
        durations.append(float(video.get('duration') or info['format']['duration']))
    if max(durations)-min(durations)>.1:
        raise ValueError('Synchronize and trim cameras to the same length')
    return media,durations[0]


def analyze(config, root):
    media,duration = inspect(config,root)
    tracks,stats = [],[]
    for i,c in enumerate(config['cameras']):
        source = local(root,c['mic']) if 'mic' in c else media[i]
        gain = c.get('gainDb',0)
        if not -18<=gain<=18:
            raise ValueError('Use a microphone trim within 18 dB')
        levels = measure(source,gain)
        if abs(len(levels)*STEP-duration)>.15:
            raise ValueError('Each mic must cover the full program, including silence')
        tracks.append(levels)
        stats.append(dict(camera=i,speechSeconds=round(sum(v>=-43 for v in levels)*STEP,2)))
    return dict(approved=False,cameras=config['cameras'],duration=duration,
                activity=stats,shots=decide(tracks,duration))


def validate(plan,duration):
    shots = plan['shots']
    if not shots or shots[0]['start']!=0 or len(shots)>200:
        raise ValueError('Begin at zero and use at most 200 shots')
    for i,shot in enumerate(shots):
        end = shots[i+1]['start'] if i+1<len(shots) else duration
        if not 0<=shot['start']<end<=duration or end-shot['start']<.1:
            raise ValueError('Check shot order and duration')
        camera = shot['camera']
        if type(camera)!=int or not 0<=camera<len(plan['cameras']):
            raise ValueError('Invalid camera')
        for key,low,high in [('zoom',1,1.35),('focusX',0,100)]:
            if key in shot and (type(shot[key]) not in (float,int) or not low<=shot[key]<=high):
                raise ValueError('Invalid framing')


def compose(plan,root,destination,preview=False):
    if not preview and plan.get('approved') is not True:
        raise ValueError('Review the preview and approve the plan first')
    media,duration = inspect(plan,root)
    if abs(plan['duration']-duration)>.1:
        raise ValueError('Source length changed')
    validate(plan,duration)
    width,height = (360,640) if preview else (1080,1920)
    cmd = ['ffmpeg','-n','-nostdin','-v','error']
    for path in media:
        cmd.extend(['-i',path])
    graph = []
    shots = plan['shots']
    for cam in range(len(media)):
        indices = [i for i,s in enumerate(shots) if s['camera']==cam]
        if indices:
            graph.append(f'[{cam}:v]setpts=PTS-STARTPTS,fps=30,split={len(indices)}'+
                         ''.join(f'[in{i}]' for i in indices))
    for i,shot in enumerate(shots):
        a = round(shot['start']*30)
        b = round((shots[i+1]['start'] if i+1<len(shots) else duration)*30)
        zoom = shot.get('zoom',1)
        x = shot.get('focusX',50)/100
        w,h = (2*round(size*zoom/2) for size in (width,height))
        graph.append(f'[in{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,'
                     f'scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,'
                     f'crop={width}:{height}:(iw-ow)*{x}:(ih-oh)*0.4,setsar=1,format=yuv420p[v{i}]')
    graph.append(''.join(f'[v{i}]' for i in range(len(shots)))+f'concat=n={len(shots)}:v=1:a=0[out]')
    cmd.extend(['-filter_complex',';'.join(graph),'-map','[out]','-map','0:a:0','-r','30','-map_metadata','-1',
                '-c:v','libx264','-threads','4','-preset','veryfast','-crf','20' if preview else '16',
                '-c:a','aac','-b:a','160k','-movflags','+faststart',destination])
    subprocess.run(cmd,check=True)
    video = next(s for s in probe(destination)['streams'] if s['codec_type']=='video')
    if abs(float(video['duration'])-duration)>.1:
        raise ValueError('Rendered duration differs from the source')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['plan','preview','render'])
    p.add_argument('project',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    root = args.project.resolve().parent
    data = json.loads(args.project.read_text())
    if args.mode=='plan':
        if args.output.resolve().parent!=root:
            p.error('Save the plan next to the project manifest')
        result = analyze(data,root)
        with args.output.open('x') as stream:
            json.dump(result,stream,indent=2)
    else:
        compose(data,root,args.output,args.mode=='preview')
