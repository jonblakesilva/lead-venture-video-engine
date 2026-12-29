"""Apply reviewed source selections and keep captions on the edited clock."""
import argparse
import json
import math
from pathlib import Path
import subprocess
from vertical import captions, probe, render


def timeline(plan, transcript, duration):
    if plan.get('approved') is not True:
        raise ValueError('Review retained ranges before rendering')
    words = [dict(w) for w in transcript['words']]
    for fix in plan.get('corrections',[]):
        index = fix['index']
        if type(index)!=int or not 0<=index<len(words):
            raise ValueError('Unknown caption index')
        word = words[index]
        if word['text']!=fix['original'] or word['start']!=fix['start']:
            raise ValueError('Caption correction belongs to a different transcript')
        word['text'] = fix['text']
    captions(words, duration)
    ranges = plan['keep']
    if not ranges or len(ranges)>100:
        raise ValueError('Select 1–100 chronological ranges')
    segments, result = [], []
    cursor = previous = 0
    for selection in ranges:
        start, end = selection['start'], selection['end']
        if duration < end <= duration + .05:
            end = duration
        if not previous <= start < end <= duration or end-start < .1:
            raise ValueError('Invalid, overlapping or very short range')
        left, right = round(start*30), round(end*30)
        if right > math.ceil(duration*30):
            raise ValueError('Selection exceeds recording')
        segments.append(dict(sourceStart=left/30, sourceEnd=right/30,
                             start=cursor/30, end=(cursor+right-left)/30))
        for word in words:
            a,b = word['start'],word['end']
            if a >= end or b <= start:
                continue
            if a < start-.00001 or b > end+.00001:
                raise ValueError('Cut crosses a word. Check source timestamps.')
            result.append(dict(text=word['text'],start=round((cursor-left)/30+max(left/30,a),6),
                               end=round((cursor-left)/30+min(right/30,b),6)))
        cursor += right-left
        previous = end
    captions(result,cursor/30)
    return segments,dict(words=result)


def splice(video, segments, target):
    # Assign each retained frame range its matching 48 kHz sample range.
    chains = ['[0:v]fps=30,split='+str(len(segments))+''.join(
        f'[src{i}]' for i in range(len(segments))),
        '[0:a]aresample=48000:async=1:first_pts=0,apad,asplit='+str(len(segments))+''.join(
        f'[snd{i}]' for i in range(len(segments)))]
    for i,s in enumerate(segments):
        a,b = round(s['sourceStart']*30),round(s['sourceEnd']*30)
        fade = (b-a)/30-.012
        chains.extend([f'[src{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{i}]',
                       f'[snd{i}]atrim=start_sample={1600*a}:end_sample={1600*b},asetpts=PTS-STARTPTS,'
                       f'afade=t=in:d=0.008,afade=t=out:st={fade}:d=0.012[a{i}]'])
    chains.append(''.join(f'[v{i}][a{i}]' for i in range(len(segments)))+
                  f'concat=n={len(segments)}:v=1:a=1[v][a]')
    subprocess.run(['ffmpeg','-nostdin','-n','-v','error','-i',video,'-filter_complex',';'.join(chains),
                    '-map','[v]','-map','[a]','-map_metadata','-1','-c:v','libx264','-crf','14',
                    '-preset','ultrafast','-threads','4','-c:a','pcm_s16le',target],check=True)


def prepare(video, plan, transcript, folder):
    source = probe(video)
    if not any(s['codec_type']=='audio' for s in source['streams']):
        raise ValueError('Expected a recording with audio')
    picture = next(s for s in source['streams'] if s['codec_type']=='video')
    duration = float(picture.get('duration') or source['format']['duration'])
    segments, edited = timeline(plan,transcript,duration)
    folder.mkdir(parents=True)
    (folder/'segments.json').write_text(json.dumps(segments,indent=2))
    (folder/'edited.json').write_text(json.dumps(edited,indent=2))
    splice(video,segments,folder/'edited.mkv')
    return edited


def mobile(folder):
    """Create a lower bitrate playback copy alongside the full render."""
    output = folder/'mobile.mp4'
    subprocess.run(['ffmpeg','-nostdin','-n','-v','error','-xerror','-i',folder/'short.mp4',
                    '-vf','scale=720:1280','-c:v','libx264','-threads','4','-preset','veryfast',
                    '-profile:v','main','-level:v','3.1','-g','30','-b:v','2300k','-maxrate','2700k',
                    '-bufsize','4400k','-pix_fmt','yuv420p','-c:a','aac','-ar','44100','-b:a','128k',
                    '-movflags','+faststart',output],check=True)
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',output,'-f','null','-'],check=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['video','transcript','plan','folder']:
        p.add_argument(name,type=Path)
    p.add_argument('--brand',type=Path,default=Path('profiles/lead-venture.example.json'))
    p.add_argument('--track',action='store_true')
    p.add_argument('--mark',type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--prepare-only',action='store_true')
    mode.add_argument('--mobile',action='store_true')
    a = p.parse_args()
    edited = prepare(a.video,json.loads(a.plan.read_text()),json.loads(a.transcript.read_text()),a.folder)
    if not a.prepare_only:
        render(a.folder/'edited.mkv',edited,a.folder/'review',json.loads(a.brand.read_text()),a.track,a.mark)
        if a.mobile:
            mobile(a.folder/'review')
