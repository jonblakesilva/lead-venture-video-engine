"""Propose cuts for bad takes from a word-level transcript.

Finds restarts (a phrase begun, abandoned and said again), spoken retake markers ("let me start
over"), filler words, stutters and long pauses. Detection is lexical: it reads the words, not the
meaning, so every proposal carries the text it would remove and nothing is cut until a person or an
agent has read the plan and set approved=true. Standard library only.

Usage: python scripts/bad_takes.py transcript.json edit-plan.json [--gap 0.8] [--no-fillers]
"""
import argparse, json, re
from pathlib import Path

FILLERS = {'um', 'uh', 'umm', 'uhh', 'erm', 'er', 'hmm', 'mm'}
FILLER_PHRASES = [('you', 'know'), ('i', 'mean'), ('sort', 'of'), ('kind', 'of')]
MARKERS = [
    ('let', 'me', 'start', 'over'), ('let', 'me', 'start', 'again'), ('let', 'me', 'try', 'that', 'again'), ('let', 'me', 'say', 'that', 'again'),
    ('start', 'over'), ('scratch', 'that'), ('take', 'two'), ('one', 'more', 'time'), ('sorry', 'again'), ('cut', 'that'), ('do', 'that', 'again'),
]
PAD = 0.06


def norm(text):
    return re.sub(r"[^a-z0-9']+", '', text.lower())


def sentence_start(words, i):
    """Index of the first word of the sentence that contains word i."""
    while i > 0 and not re.search(r'[.!?]["\')\]]?$', words[i - 1]['text'].strip()):
        i -= 1
    return i


def detect(words, gap=0.8, fillers=True, max_n=6, window=8):
    """Return proposed cuts, sorted and non-overlapping. `words` is a list of {text, start, end}."""
    tok = [norm(w['text']) for w in words]
    n_words = len(words)
    found = []

    def add(i, j, kind, reason, confidence):
        # Remove words i..j-1: from the start of word i to the start of word j.
        start = max(0.0, float(words[i]['start']) - PAD)
        end = float(words[j]['start']) - PAD if j < n_words else float(words[j - 1]['end']) + PAD
        if end - start > 0.05:
            found.append({'start': round(start, 3), 'end': round(end, 3), 'kind': kind, 'reason': reason, 'confidence': confidence,
                          'text': ' '.join(w['text'] for w in words[i:j]), 'approved': False})

    # Restarts: the same run of words begins again a moment later. The first attempt is removed.
    i = 0
    while i < n_words:
        best = None
        for n in range(min(max_n, n_words - i), 1, -1):
            run = tok[i:i + n]
            if not all(run):
                continue
            for j in range(i + 1, min(i + n + window, n_words - n) + 1):
                if tok[j:j + n] == run:
                    # A finished sentence followed by a similar opening is normal speech ("We need
                    # reviews. We need them now."), so short repeats across a full stop are left alone.
                    finished = any(re.search(r'(?<!\.)[.!?]["\')\]]?$', w['text'].strip()) for w in words[i:j])
                    if finished and n < 4:
                        continue
                    # "if you need anything or if you know a friend" is a list, not a restart.
                    if tok[j - 1] in {'or', 'and', 'nor', 'but'} and j - 1 - i > n:
                        continue
                    # Two common words coming back much later ("the service ... uses the service") is just speech.
                    if n == 2 and j - i > 6:
                        continue
                    # "your own phone, run your own estimates" is a list. A real restart this short has a pause or comma right before it.
                    if n == 2 and j - i > 3 and not words[j - 1]['text'].rstrip().endswith((',', '-')) and float(words[j]['start']) - float(words[j - 1]['end']) < 0.25:
                        continue
                    best = (n, j)
                    break
            if best:
                break
        if best:
            n, j = best
            add(i, j, 'restart', f'Phrase restarted: "{" ".join(w["text"] for w in words[j:j + n])}"', 'high' if n >= 3 else 'medium')
            i = j
            continue
        i += 1

    # Short false starts: "Ask for, [pause] ask if you can". One repeated word is weak evidence, so it
    # also needs a comma and a pause right before the second attempt.
    for j in range(2, n_words):
        if words[j - 1]['text'].rstrip().endswith((',', '-')) and float(words[j]['start']) - float(words[j - 1]['end']) >= 0.4:
            for i in range(j - 2, max(-1, j - 4), -1):
                if re.search(r'[.!?]["\')\]]?$', words[i]['text'].strip()):
                    break
                if len(tok[i]) > 2 and tok[i] == tok[j]:
                    add(i, j, 'restart', f'Possible false start on "{words[j]["text"]}"', 'low')
                    break

    # Stutters: the same word twice in a row.
    for i in range(n_words - 1):
        if tok[i] and tok[i] == tok[i + 1] and len(tok[i]) > 1:
            add(i, i + 1, 'stutter', f'Repeated word "{words[i]["text"]}"', 'medium')

    # Spoken retake markers: drop the abandoned sentence and the marker itself.
    for marker in MARKERS:
        m = len(marker)
        for i in range(n_words - m + 1):
            if tuple(tok[i:i + m]) == marker:
                add(sentence_start(words, i), i + m, 'retake-marker', 'Speaker asked for a retake: "' + ' '.join(marker) + '"', 'high')

    if fillers:
        for i, t in enumerate(tok):
            if t in FILLERS:
                add(i, i + 1, 'filler', f'Filler "{words[i]["text"]}"', 'high')
        for phrase in FILLER_PHRASES:
            m = len(phrase)
            for i in range(n_words - m + 1):
                # Only when set off by commas or pauses, so "kind of blue" is left alone.
                if tuple(tok[i:i + m]) == phrase and words[i + m - 1]['text'].rstrip().endswith(',') and (i == 0 or words[i - 1]['text'].rstrip().endswith(',')):
                    add(i, i + m, 'filler', 'Filler phrase "' + ' '.join(phrase) + '"', 'low')

    for left, right in zip(words, words[1:]):
        start, end = float(left['end']) + 0.15, float(right['start']) - 0.15
        if end - start >= gap:
            found.append({'start': round(start, 3), 'end': round(end, 3), 'kind': 'pause', 'reason': 'Long pause', 'confidence': 'medium', 'text': '', 'approved': False})

    # Merge overlaps so apply_cuts.py never receives overlapping ranges.
    found.sort(key=lambda c: (c['start'], -c['end']))
    merged = []
    for c in found:
        if merged and c['start'] <= merged[-1]['end']:
            last = merged[-1]
            if c['end'] > last['end']:
                last['end'] = c['end']
            if c['kind'] != last['kind'] and c['kind'] not in last['kind'].split('+'):
                last['kind'] += '+' + c['kind']
                last['reason'] += '; ' + c['reason']
            if c['text'] and c['text'] not in last['text']:
                last['text'] = (last['text'] + ' ' + c['text']).strip()
        else:
            merged.append(dict(c))
    return merged


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('transcript'); p.add_argument('output')
    p.add_argument('--gap', type=float, default=0.8, help='Shortest pause, in seconds, proposed as a cut')
    p.add_argument('--no-fillers', action='store_true')
    a = p.parse_args(argv)
    words = json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words']
    cuts = detect(words, gap=a.gap, fillers=not a.no_fillers)
    plan = {'review_required': True, 'approved': False,
            'note': 'Lexical detection only. Read each text field, delete proposals that would remove wanted words, set each kept cut approved=true, then set approved=true.',
            'cuts': cuts}
    Path(a.output).write_text(json.dumps(plan, indent=2), encoding='utf-8')
    removed = sum(c['end'] - c['start'] for c in cuts)
    print(f'{len(cuts)} proposed cuts, {removed:.1f}s; review before applying')


if __name__ == '__main__':
    main()
