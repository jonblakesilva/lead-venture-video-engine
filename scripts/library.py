"""Import reviewed JSON data only and generate original local cue sounds."""
import argparse
import json
import math
from pathlib import Path
import struct
import wave
from deck import EFFECTS


def template(data):
    if data.get('style') != 'letter' or not 3 <= len(data['slides']) <= 20:
        raise ValueError('Expected a letter deck')
    slides = []
    for item in data['slides']:
        if set(item) - {'headline','body','tag','effect'} or not item.get('headline'):
            raise ValueError('Only text and known effects are supported')
        if any(type(v) != str or len(v)>500 for v in item.values()):
            raise ValueError('Invalid slide text')
        if item.get('effect','rise') not in EFFECTS:
            raise ValueError('Invalid effect')
        slides.append(item)
    return dict(approved=False, style='letter', slides=slides)


def references(rows):
    seen = set()
    for row in rows:
        key = (row['creator'],row['id'])
        if key in seen or not all(isinstance(v,str) and v.strip() for v in key):
            raise ValueError('Duplicate or missing creator/id')
        seen.add(key)
        for metric in ('likes','comments','views'):
            if type(row[metric]) != int or row[metric] < 0:
                raise ValueError('Invalid count')
        yield dict(creator=key[0], id=key[1], likes=row['likes'], comments=row['comments'],
                   comparable=row.get('comparable') is True, views=row['views'],
                   engagement=(row['likes']+row['comments'])/row['views'] if row['views'] else None)


def sounds(folder):
    manifest = []
    for name, hz, end, seconds in [('tick',1300,900,.09),('lift',320,880,.36),('drop',220,65,.26)]:
        path = folder/(name+'.wav')
        with wave.open(str(path),'wb') as wav:
            wav.setparams((1,2,44100,0,'NONE','not compressed'))
            frames = bytearray()
            for i in range(round(seconds*44100)):
                t = i/44100
                envelope = min(1,t/.008)*(1-t/seconds)**2
                phase = 2*math.pi*(hz*t+(end-hz)*t*t/(2*seconds))
                frames.extend(struct.pack('<h',round(8000*envelope*math.sin(phase))))
            wav.writeframes(frames)
        manifest.append(dict(path=path.name, source='scripts/library.py', rights='Synthesized sine sweep, no source samples'))
    return manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['sounds','references','template'])
    p.add_argument('folder',type=Path)
    p.add_argument('--manifest',type=Path)
    a = p.parse_args()
    a.folder.mkdir(parents=True)
    if a.mode=='sounds':
        result = sounds(a.folder)
    else:
        data = json.loads(a.manifest.read_text())
        if data.get('authorized') is not True or not all(
            isinstance(data.get(k),str) and data[k].strip() for k in ('source','license')):
            raise ValueError('Review source and license before importing')
        result = template(data['data']) if a.mode=='template' else list(references(data['data']))
        (a.folder/'rights.json').write_text(json.dumps({k:data[k] for k in ('source','license')}))
    (a.folder/(a.mode+'.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
