"""Generate distinct, reviewable framing plans without changing spoken content."""
import argparse
import json
from pathlib import Path

from director import validate
from vertical import captions


def directions(plan, words):
    duration = plan['duration']
    validate(plan,duration)
    cues = captions(words,duration)
    boundaries = [(cue['start'],prev['text']) for prev,cue in zip(cues,cues[1:])]
    styles = {'interview':(2.5,1.12),'rhythm':(1.7,1.18),'restrained':(4.,1.06)}
    for style,(spacing,zoom) in styles.items():
        result = []
        for i,base in enumerate(plan['shots']):
            end = plan['shots'][i+1]['start'] if i+1<len(plan['shots']) else duration
            result.append(dict(base))
            for start,prior in boundaries:
                if start-result[-1]['start']<spacing or start>end-spacing*.6:
                    continue
                if style=='interview' and not prior.endswith(('?','!','.')):
                    continue
                if style=='restrained' and (start<duration*.45 or result[-1]['start']!=base['start']):
                    continue
                tight = result[-1].get('zoom',1)<=1
                reason = 'answer' if prior.endswith('?') else 'phrase'
                result.append(dict(base,start=start,zoom=zoom if tight else 1,reason=reason))
        directed = dict(plan,approved=False,style=style,shots=result)
        validate(directed,duration)
        yield directed


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('plan',type=Path)
    p.add_argument('transcript',type=Path)
    args = p.parse_args()
    for proposal in directions(json.loads(args.plan.read_text()),json.loads(args.transcript.read_text())['words']):
        target = args.plan.with_suffix('.'+proposal['style']+'.json')
        with target.open('x') as f:
            json.dump(proposal,f,indent=2)
