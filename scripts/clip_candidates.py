"""Suggest standalone clips from a transcript, strongest first.

Every sentence is tried as a starting point. Clips that open on a hook score higher, openings that lean
on something said earlier ("Third, you need...") score lower, and clips end on a finished sentence,
preferably where the speaker pauses. These are suggestions from wording and pauses, not predicted views.
"""
import argparse, json, re
from pathlib import Path
from clean_cuts import ending
from hooks import opening, score

DEPENDENT = {'and', 'but', 'so', 'or', 'then', 'also', 'because', 'second', 'third', 'fourth', 'fifth', 'next', 'finally',
             'it', "it's", 'they', "they're", 'that', "that's", 'this', "this's", 'he', 'she', 'those', 'these', 'which'}
STOP = re.compile(r'[.!?]["\')\]]?$')


def candidates(words, low=25, high=60):
    if not words:
        return []
    stops = [i for i, w in enumerate(words) if STOP.search(w['text'].strip())]
    starts = [0] + [i + 1 for i in stops if i + 1 < len(words)]
    # A transcript with little punctuation still needs somewhere to start and stop.
    if len(starts) < 2:
        starts, stops = list(range(0, len(words), 12)), list(range(len(words)))
    found = []
    for i in starts:
        begin = float(words[i]['start'])
        ends = [j for j in stops if j >= i and low <= float(words[j]['end']) - begin <= high]
        if not ends:
            continue
        pause = lambda j: min(1.5, float(words[j + 1]['start']) - float(words[j]['end'])) if j + 1 < len(words) else 1.5
        j = max(ends, key=lambda k: (round(pause(k), 1), k))
        text = ' '.join(w['text'] for w in words[i:j + 1])
        hook, end = score(opening(text)), ending(words, j)
        first = re.sub(r"[^a-z']", '', words[i]['text'].lower())
        leans = i > 0 and first in DEPENDENT
        found.append({'start': begin, 'end': float(words[j]['end']), 'transcript': text, 'ending': end, 'opening': hook, 'needs_context': leans,
                      'score': round(hook['score'] - (25 if leans else 0) - (0 if end['complete'] else 15) + 10 * pause(j)), 'approved': False})
    chosen = []
    for c in sorted(found, key=lambda c: (-c['score'], c['start'])):
        if all(c['end'] <= o['start'] or c['start'] >= o['end'] for o in chosen):
            chosen.append(c)
    return [{'id': f'clip-{n:03d}', **c} for n, c in enumerate(chosen, 1)]


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('transcript'); p.add_argument('output')
    p.add_argument('--min', type=float, default=25); p.add_argument('--max', type=float, default=60)
    a = p.parse_args()
    if not 0 < a.min <= a.max:
        raise SystemExit('Invalid duration bounds')
    out = candidates(json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words'], a.min, a.max)
    Path(a.output).write_text(json.dumps({'candidates': out, 'review_required': True}, indent=2), encoding='utf-8')
