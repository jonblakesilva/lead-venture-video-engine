"""Score opening lines, and look up hook formulas.

Uses the ig-reel hook scorer by Jake Schincariol (MIT, third_party/ig-reel). It is good at catching
weak openers: greetings, slow starts, nothing concrete. It does not predict views. By its author's
own test it is close to a coin flip at telling a good creator's hits from their misses.
Spoken words are never rewritten; a low score means pick a better start point or on-screen line.

Usage:
  python scripts/hooks.py clips clip-plan.json          rank the clips in a plan by opening line
  python scripts/hooks.py score "I lost $18,000 on one missing contract."
  python scripts/hooks.py formulas [search word]
"""
import argparse, json, re, sys
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / 'third_party' / 'ig-reel'
sys.path.insert(0, str(LIB))
import hookscore  # noqa: E402


def opening(text, limit=16):
    """First sentence of a clip, capped at what a viewer hears in about six seconds."""
    first = re.split(r'(?<=[.!?])\s+', text.strip(), maxsplit=1)[0]
    return ' '.join(first.split()[:limit])


def score(text):
    results, overall, verdict, flags = hookscore.run(text)
    weakest = min(results, key=lambda k: results[k][0])
    return {'text': text, 'score': round(overall), 'verdict': verdict.lower(), 'fix_first': f'{weakest.lower()}: {results[weakest][1]}', 'flags': flags}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('clips').add_argument('plan')
    sub.add_parser('score').add_argument('text')
    sub.add_parser('formulas').add_argument('search', nargs='?', default='')
    a = p.parse_args(argv)
    if a.cmd == 'clips':
        rows = [{'clip': c['id'], **score(opening(c['transcript']))} for c in json.loads(Path(a.plan).read_text(encoding='utf-8'))['candidates'] if c.get('transcript', '').strip()]
        print(json.dumps(sorted(rows, key=lambda r: -r['score']), indent=2, ensure_ascii=False))
    elif a.cmd == 'score':
        if not a.text.strip():
            raise SystemExit('Nothing to score')
        print(json.dumps(score(a.text), indent=2, ensure_ascii=False))
    else:
        for h in json.loads((LIB / 'hooks.json').read_text(encoding='utf-8'))['hooks']:
            if a.search.lower() in json.dumps(h).lower():
                print(f'{h["name"]}\n  {h["template"]}\n  On screen: {h["on_screen"]}\n  Watch out: {h["trap"]}\n')


if __name__ == '__main__':
    main()
