"""Flag possible mistakes for human review. Never approve or apply a cut."""
import argparse
import json
from pathlib import Path
import re

from assist import takes


def encode(lines, model):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(model/'tokenizer.json'))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding()
    session = ort.InferenceSession(str(model/'model.onnx'),providers=['CPUExecutionProvider'])
    for index in range(0,len(lines),32):
        rows = tokenizer.encode_batch(lines[index:index+32])
        inputs = {'input_ids':np.array([r.ids for r in rows],dtype=np.int64),
                  'attention_mask':np.array([r.attention_mask for r in rows],dtype=np.int64),
                  'token_type_ids':np.array([r.type_ids for r in rows],dtype=np.int64)}
        hidden = session.run(None,{i.name:inputs[i.name] for i in session.get_inputs()})[0]
        mask = inputs['attention_mask'][:,:,None]
        pooled = (hidden*mask).sum(1)/mask.sum(1)
        yield from pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9)


def clauses(words):
    group = []
    for w in words:
        if group and (w['start']-group[-1]['end']>.65 or len(group)>=28
                      or group[-1]['text'].endswith(('.','!','?'))):
            yield group
            group = []
        group.append(w)
    if group:
        yield group


def semantic(words, model, threshold=.55):
    groups = [g for g in clauses(words) if len(g)>=4]
    if len(groups)<2:
        return
    texts = [' '.join(w['text'] for w in g) for g in groups]
    vectors = list(encode(texts,model))
    for i,group in enumerate(groups):
        for j in range(i+1,min(i+5,len(groups))):
            if groups[j][0]['start']-group[-1]['end']>20:
                break
            score = float(vectors[i] @ vectors[j])
            if score>=threshold:
                yield dict(start=group[0]['start'],end=group[-1]['end'],excerpt=texts[i],
                           reason='similar meaning',similarity=round(score,4),
                           compareStart=groups[j][0]['start'],following=[texts[j]])


def flags(words,model=None):
    yield from takes(words)
    tokens = [re.sub(r'[^\w]+','',w['text'].casefold()) for w in words]
    for i,w in enumerate(words):
        reason = None
        if tokens[i] in {'um','umm','uh','uhh','erm'}:
            reason = 'filler'
        elif tokens[i] in {'fuck','shit','dammit'}:
            reason = 'possible outtake'
        elif tokens[i]:
            for count in (3,2,1):
                if (tokens[i:i+count]==tokens[i+count:i+2*count]
                        and words[i+count]['start']-words[i+count-1]['end']<1.5):
                    yield dict(start=w['start'],end=words[i+count-1]['end'],reason='repeated phrase',
                               excerpt=' '.join(t['text'] for t in words[i:i+2*count]))
                    break
        if reason:
            yield dict(start=w['start'],end=w['end'],reason=reason,excerpt=w['text'])
    if model:
        yield from semantic(words,model)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('transcript',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--model',type=Path)
    a = p.parse_args()
    transcript = json.loads(a.transcript.read_text())
    words = transcript['words']
    suggestions = list(flags(words,a.model))
    for issue in transcript.get('review',[]):
        index = issue['index']
        word = words[index]
        suggestions.append(dict(start=word['start'],end=word['end'],reason=issue['reason'],
                                excerpt=word['text'],index=index))
    report = dict(approved=False,words=words,flags=sorted(suggestions,key=lambda x:x['start']))
    a.folder.mkdir(parents=True)
    (a.folder/'flags.json').write_text(json.dumps(report,indent=2))
    page = Path(__file__).with_name('retakes.html').read_text()
    (a.folder/'review.html').write_text(page.replace('REVIEW_DATA',json.dumps(report).replace('<',r'\u003c')))
