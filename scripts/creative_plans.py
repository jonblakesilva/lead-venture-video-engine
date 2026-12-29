"""Independent creative edits: plan up to three different edits of each approved clip.

Unlike variants.py, which only restyles the same props, each plan here makes its own choices from
what is said in the clip. Educational builds a split screen with on-screen points. Energy opens on
a hook, punches in on sentence changes and adds a full-screen statement. Premium keeps the frame
clean with one pull quote. Every on-screen word is copied from the transcript, and each plan lists
its evidence. Plans start unapproved; an agent or a person edits and approves them, then
`--jobs` writes batch render files for the approved plans only.

Usage:
  python scripts/creative_plans.py plan clip-props.json out/plans.json [--count 3] [--speaker "Name|Title"] [--sfx public/sfx/manifest.json]
  python scripts/creative_plans.py jobs out/plans.json out/jobs
"""
import argparse, copy, json, re
from pathlib import Path

NUMBER = re.compile(r'^\$?(\d[\d,]*(?:\.\d+)?)(%|k|K)?[.,!?]?$')
STOP = {'the', 'a', 'an', 'and', 'or', 'but', 'so', 'to', 'of', 'in', 'on', 'for', 'with', 'that', 'this', 'is', 'are', 'was', 'it', 'you', 'your', 'i', 'we', 'they', 'if', 'then', 'just', 'really', 'very'}


def sentences(words):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r'[.!?]["\')\]]?$', w['text'].strip()):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return [{'start': float(s[0]['start']), 'end': float(s[-1]['end']), 'text': ' '.join(w['text'] for w in s), 'words': s} for s in out]


def key_phrase(sentence, limit=6):
    """A short run of the speaker's exact words, starting at the first content word."""
    ws = sentence['words']
    i = next((k for k, w in enumerate(ws) if re.sub(r'\W', '', w['text'].lower()) not in STOP), 0)
    phrase = ' '.join(w['text'] for w in ws[i:i + limit])
    return re.sub(r'[,;:.!?]+$', '', phrase)


def spoken_numbers(words):
    found = []
    for i, w in enumerate(words):
        m = NUMBER.match(w['text'].strip())
        if not m:
            continue
        value = float(m.group(1).replace(',', '')) * (1000 if (m.group(2) or '').lower() == 'k' else 1)
        # Stay inside the clause, so the label never mixes in words from the sentence before or after.
        lo, hi = i, i + 1
        while lo > max(0, i - 3) and not re.search(r'[.,;:!?]$', words[lo - 1]['text'].strip()):
            lo -= 1
        while hi < min(len(words), i + 4) and not re.search(r'[.,;:!?]$', words[hi - 1]['text'].strip()):
            hi += 1
        context = re.sub(r'^[^A-Za-z0-9$]+|[,;:.!?]+$', '', ' '.join(x['text'] for x in words[lo:hi]))
        found.append({'t': float(w['start']), 'value': value, 'prefix': '$' if w['text'].strip().startswith('$') else '', 'suffix': '%' if m.group(2) == '%' else '', 'context': context})
    return found


def cue(sfx, name, at, volume=0.4):
    return [{'at': round(max(0, at), 2), 'file': sfx[name], 'volume': volume}] if name in sfx else []


def educational(props, sents, numbers, duration, sfx, speaker):
    visuals, evidence, cues = [], [], []
    used = -1.0
    for n in numbers[:2]:
        start, end = max(0.0, n['t'] - 0.3), min(duration, n['t'] + 3.5)
        if start < used or end - start < 1.5:
            continue
        visuals.append({'start': round(start, 2), 'end': round(end, 2), 'mode': 'panel',
                        'scene': {'id': 'revenue-counter', 'title': n['context'], 'metric': n['value'], 'prefix': n['prefix'], 'suffix': n['suffix']}})
        evidence.append({'visual': len(visuals) - 1, 'text': n['context'], 'start': n['t']})
        cues += cue(sfx, 'pop', start)
        used = end
    block = [s for s in sents if s['start'] >= used and len(s['words']) >= 3]
    for k in range(0, len(block), 3):
        group = block[k:k + 3]
        start, end = group[0]['start'], min(duration, group[-1]['end'] + 0.4)
        if end - start < 2.5:
            continue
        items = [key_phrase(s) for s in group]
        visuals.append({'start': round(start, 2), 'end': round(end, 2), 'mode': 'panel',
                        'scene': {'id': 'numbered-list' if len(items) > 1 else 'typing-animation', 'title': items[0] if len(items) == 1 else 'Key points', 'items': items}})
        evidence.append({'visual': len(visuals) - 1, 'text': ' / '.join(s['text'] for s in group), 'start': start})
        cues += cue(sfx, 'whoosh', start - 0.15, 0.3)
    visuals.sort(key=lambda v: v['start'])
    props.update(layout='split', style='educational', captionStyle='educational', visuals=visuals, sfx=cues)
    return evidence


def energy(props, sents, numbers, duration, sfx, speaker):
    visuals, evidence, effects, cues = [], [], [], []
    first = sents[0] if sents else None
    if first and len(first['words']) <= 10:
        props['hook'] = {'text': re.sub(r'[.]+$', '', first['text']), 'end': round(min(duration, first['end'] + 0.3), 2)}
        evidence.append({'visual': 'hook', 'text': first['text'], 'start': first['start']})
    for i, s in enumerate(sents[1:], 1):
        if i % 2 == 1 and s['end'] - s['start'] >= 0.8:
            effects.append({'start': round(s['start'], 2), 'end': round(s['end'], 2), 'type': 'punch', 'amount': 0.12})
            cues += cue(sfx, 'pop', s['start'], 0.25)
    short = [s for s in sents[1:] if 2 <= len(s['words']) <= 5 and s['end'] - s['start'] >= 0.9]
    if short:
        s = max(short, key=lambda x: len(x['text']))
        end = min(duration, max(s['end'], s['start'] + 1.6))
        visuals.append({'start': round(s['start'], 2), 'end': round(end, 2), 'mode': 'full', 'scene': {'id': 'full-screen', 'title': re.sub(r'[,]+$', '', s['text']), 'video': props.get('video', '')}})
        evidence.append({'visual': 0, 'text': s['text'], 'start': s['start']})
        cues += cue(sfx, 'impact', s['start'], 0.45)
    for n in numbers[:1]:
        chips = [n['prefix'] + (f'{n["value"]:,.0f}' if n['value'] == int(n['value']) else f'{n["value"]:,}') + n['suffix']]
        visuals.append({'start': round(n['t'], 2), 'end': round(min(duration, n['t'] + 2.5), 2), 'mode': 'float', 'scene': {'items': chips}})
        evidence.append({'visual': len(visuals) - 1, 'text': n['context'], 'start': n['t']})
    visuals.sort(key=lambda v: v['start'])
    props.update(layout='full', style='energy', captionStyle='energy', visuals=visuals, effects=effects, sfx=cues, progress=True)
    return evidence


def premium(props, sents, numbers, duration, sfx, speaker):
    visuals, evidence = [], []
    if speaker and speaker[0]:
        props['lowerThird'] = {'start': 0.5, 'end': round(min(duration, 4.0), 2), 'name': speaker[0], 'title': speaker[1] if len(speaker) > 1 else ''}
    quotes = [s for s in sents if 7 <= len(s['words']) <= 20 and s['start'] > 2]
    if quotes:
        s = max(quotes, key=lambda x: len(x['words']))
        visuals.append({'start': round(s['start'], 2), 'end': round(min(duration, s['end'] + 0.5), 2), 'mode': 'pip', 'scene': {'id': 'quote', 'quote': s['text'], 'author': speaker[0] if speaker else ''}})
        evidence.append({'visual': 0, 'text': s['text'], 'start': s['start']})
    props.update(layout='full', style='premium', captionStyle='premium', visuals=visuals, effects=[], sfx=cue(sfx, 'swipe', visuals[0]['start'] - 0.1, 0.2) if visuals else [])
    return evidence


BUILDERS = [('educational', educational), ('energy', energy), ('premium', premium)]


def make_plans(clips, count=3, speaker=None, sfx=None):
    plans = []
    for clip in clips:
        name = clip['name']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
            raise ValueError('Invalid clip name')
        words = clip['props'].get('words') or []
        duration = float(clip['props'].get('durationSeconds') or (words[-1]['end'] if words else 0))
        sents, numbers = sentences(words), spoken_numbers(words)
        for variation, build in BUILDERS[:count]:
            props = copy.deepcopy(clip['props'])
            props.pop('hook', None)
            evidence = build(props, sents, numbers, duration, sfx or {}, speaker)
            plans.append({'plan_id': f'{name}-{variation}', 'clip': name, 'variation': variation, 'approved': False, 'composition': 'Short',
                          'summary': f'{len(props.get("visuals", []))} visuals, {len(props.get("effects", []))} camera effects, {len(props.get("sfx", []))} sound cues',
                          'evidence': evidence, 'props': props})
    return plans


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    a1 = sub.add_parser('plan'); a1.add_argument('inputs'); a1.add_argument('output'); a1.add_argument('--count', type=int, default=3, choices=[1, 2, 3])
    a1.add_argument('--speaker', help='"Name|Title" for the premium lower third'); a1.add_argument('--sfx', help='Sound manifest from sound_library.py')
    a2 = sub.add_parser('jobs'); a2.add_argument('plans'); a2.add_argument('output')
    a = p.parse_args(argv)
    if a.cmd == 'plan':
        sfx = {}
        if a.sfx:
            sfx = {s['id']: s['path'] for s in json.loads(Path(a.sfx).read_text()) if s.get('approved') is True}
        plans = make_plans(json.loads(Path(a.inputs).read_text()), a.count, a.speaker.split('|') if a.speaker else None, sfx)
        Path(a.output).parent.mkdir(parents=True, exist_ok=True)
        Path(a.output).write_text(json.dumps({'review_required': True, 'plans': plans}, indent=2))
        print(f'{len(plans)} plans written. Review each one, edit the props, then set approved=true.')
        return
    plans = [x for x in json.loads(Path(a.plans).read_text())['plans'] if x.get('approved') is True]
    jobs = [{'name': x['plan_id'], 'composition': x.get('composition', 'Short'), 'props': x['props']} for x in plans]
    out = Path(a.output); out.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(jobs), 10):
        (out / f'jobs-{i // 10 + 1:03d}.json').write_text(json.dumps(jobs[i:i + 10], indent=2))
    print(f'{len(jobs)} approved plans written as render jobs')


if __name__ == '__main__':
    main()
