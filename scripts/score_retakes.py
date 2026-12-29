"""Measure how well retakes.py finds repeated takes.

Takes real sentences from a clean transcript, puts a second attempt right after some of them, and counts
what gets flagged. Pairs come from a JSON list of {"first", "second"}: the same point said two ways.
The clean transcript has no retakes, so anything flagged there is a false alarm.

Usage: python scripts/score_retakes.py transcript.json pairs.json --model out/minilm
"""
import argparse, json
from pathlib import Path

from assist import takes
from multiply_content import sentences
from retakes import clauses, semantic


def spoken(text, at):
    out = []
    for w in text.split():
        out.append({'text': w, 'start': round(at, 3), 'end': round(at + .22, 3)}); at += .28
    return out, at + .75


def join(lines):
    words, at = [], 0.0
    for line in lines:
        part, at = spoken(line, at); words += part
    return words


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('transcript'); p.add_argument('pairs'); p.add_argument('--model', type=Path, required=True)
    a = p.parse_args()
    clean = json.loads(Path(a.transcript).read_text())['words']
    pairs = json.loads(Path(a.pairs).read_text())
    # Neutral lines between pairs, so each retake is judged on its own.
    filler = ['The weather turned cold early this year.', 'My truck needs new tires before winter.', 'Lunch is at noon on Fridays.', 'The office printer is out of paper again.']
    lines, owner = [], {}
    for i, pair in enumerate(pairs):
        owner[len(lines)] = i; lines += [pair['first'], pair['second'], filler[i % 4]]
    words = join(lines)
    starts = {}
    for n, s in enumerate(sentences(words)):
        starts[s['start']] = n
    word_rules = {starts.get(t['start']) for t in takes(words)}
    print(f'{len(pairs)} retakes. Word rules alone find {sum(k in word_rules for k in owner)}.')
    clauses_clean = sum(1 for g in clauses(clean) if len(g) >= 4)
    for threshold in (.45, .5, .55, .6, .65, .7, .78):
        found = {starts.get(f['start']) for f in semantic(words, a.model, threshold)}
        hit = sum(k in found or k in word_rules for k in owner)
        false = list(semantic(clean, a.model, threshold))
        print(f'threshold {threshold:.2f}: finds {hit}/{len(pairs)}, false alarms {len(false)} in {clauses_clean} clean sentences')
        if threshold in (.55, .6):
            for f in false: print('     ', f['similarity'], f['excerpt'][:60], '<>', f['following'][0][:60])


if __name__ == '__main__':
    main()
