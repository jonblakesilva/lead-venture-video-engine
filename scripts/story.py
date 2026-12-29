"""Draft a contiguous Q&A carousel from a reviewed caption timeline."""
import argparse
import json
from pathlib import Path
import re


def sentences(scenes):
    current = []
    for scene in scenes:
        for word in scene['words']:
            current.append(word)
            if re.search(r'[.!?][”"’]?$' ,word['text']):
                yield current
                current = []


def join(words):
    return ' '.join(w['text'] for w in words)


def split_copy(words):
    text = join(words)
    if len(text)<=56:
        return text,''
    breaks = [i for i in range(2,len(words)-1) if len(join(words[:i]))<=60]
    if not breaks:
        raise ValueError('Shorten the headline manually')
    def score(i):
        penalty = 0 if words[i-1]['text'].endswith((',',':',';')) else 18
        if words[i-1]['text'].casefold() in ('to','a','an','for','the','with','and'):
            penalty += 18
        return penalty + abs(39-len(join(words[:i])))
    cut = min(breaks,key=score)
    return join(words[:cut]),join(words[cut:])


def draft(timeline):
    units = list(sentences(timeline['scenes']))
    candidates = []
    for i,q in enumerate(units):
        if '?' not in q[-1]['text'] or not 4<=len(q)<=24:
            continue
        groups = [q]
        for sentence in units[i+1:]:
            if ('?' in sentence[-1]['text'] or len(join(sentence))>180
                    or sentence[0]['start']-groups[-1][-1]['end']>3):
                break
            if len(sentence)<4:
                if len(groups)==1:
                    groups.append(sentence[:])
                else:
                    groups[-1] = groups[-1]+sentence
            elif len(groups)>1 and len(groups[-1])<4:
                groups[-1] = groups[-1]+sentence
            else:
                groups.append(sentence[:])
            if len(groups)==6:
                break
        if len(groups)>=3 and len(groups[-1])>=4:
            candidates.append(groups)
    if not candidates:
        raise ValueError('No question with two complete answer points. Review punctuation or draft manually.')
    groups = max(candidates,key=lambda g:len(g))
    slides, sources = [],[]
    for i,words in enumerate(groups):
        if i==0 and len(words)>4 and words[0]['text'].casefold() in ('or','and','but','so'):
            # A question that opened mid-conversation should stand on its own as a cover.
            words = [dict(words[1],text=words[1]['text'][:1].upper()+words[1]['text'][1:]),*words[2:]]
        headline,body = split_copy(words)
        slides.append(dict(tag='THE QUESTION' if i==0 else f'ANSWER  /  {i:02d}',
                           headline=headline,body=body))
        sources.append(dict(slide=i+1,start=words[0]['start'],end=words[-1]['end'],excerpt=join(words)))
    return dict(approved=False,style='letter',seconds=5,slides=slides),sources


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('timeline',type=Path)
    p.add_argument('output',type=Path)
    a = p.parse_args()
    proposal,evidence = draft(json.loads(a.timeline.read_text()))
    a.output.mkdir(parents=True)
    (a.output/'draft.json').write_text(json.dumps(proposal,indent=2,ensure_ascii=False))
    (a.output/'sources.json').write_text(json.dumps(evidence,indent=2,ensure_ascii=False))
