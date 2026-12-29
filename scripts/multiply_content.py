"""Content multiplier: check a content plan against the transcript, then export ready-to-review files.

`draft` builds a starting plan from the transcript: chapter breaks at long pauses and candidate
quotes, all in the speaker's exact words. An agent or a person then writes titles, posts and emails
into the plan. `export` refuses the plan unless it is approved, every piece of evidence appears in
the transcript, every chapter time is real, and every number in the copy was actually said (or is
listed under approved_facts). Nothing is published.

Usage:
  python scripts/multiply_content.py draft transcript.json content-plan.json
  python scripts/multiply_content.py export transcript.json content-plan.json out/content
"""
import argparse, csv, json, re
from pathlib import Path

NUMBER = re.compile(r'\$?\d[\d,]*(?:\.\d+)?%?')
WORDS = {'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10', 'twenty': '20', 'thirty': '30', 'fifty': '50', 'hundred': '100'}


def norm(text):
    return re.sub(r'\s+', ' ', re.sub(r"[^a-z0-9$%.' ]+", ' ', text.lower())).strip()


def digits(token):
    return re.sub(r'[^0-9.]', '', token).rstrip('.')


def stamp(seconds):
    s = int(seconds)
    return f'{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s // 60}:{s % 60:02d}'


def sentences(words):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r'[.!?]["\')\]]?$', w['text'].strip()):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return [{'start': s[0]['start'], 'end': s[-1]['end'], 'text': ' '.join(w['text'] for w in s)} for s in out]


def draft(words, min_chapter=60.0, pause=1.2):
    sents = sentences(words)
    chapters, last = [], None
    for i, s in enumerate(sents):
        gap = s['start'] - sents[i - 1]['end'] if i else 99
        if last is None or (gap >= pause and s['start'] - last >= min_chapter):
            chapters.append({'start': round(s['start'], 2), 'title': '', 'evidence': s['text']})
            last = s['start']
    if chapters:
        chapters[0]['start'] = 0
    quotes = [{'quote': s['text'], 'start': round(s['start'], 2), 'end': round(s['end'], 2)} for s in sents if 8 <= len(s['text'].split()) <= 28][:20]
    return {'approved': False, 'review_required': True,
            'note': 'Fill in titles and copy. Use only what the transcript supports. Each item needs evidence: exact words from the transcript.',
            'approved_facts': [], 'titles': [], 'description': {'text': '', 'evidence': []}, 'chapters': chapters, 'quote_candidates': quotes,
            'posts': [{'platform': 'linkedin', 'text': '', 'evidence': []}], 'emails': [{'subject': '', 'body': '', 'evidence': []}],
            'blog_outline': {'title': '', 'sections': [{'heading': '', 'points': [], 'evidence': []}]}}


def check(plan, words):
    """Return a list of problems. Empty means the plan is grounded in the transcript."""
    text = norm(' '.join(w['text'] for w in words))
    duration = float(words[-1]['end']) if words else 0.0
    said = {digits(m) for m in NUMBER.findall(text)} | {v for k, v in WORDS.items() if re.search(rf'\b{k}\b', text)}
    allowed = said | {digits(m) for fact in plan.get('approved_facts', []) for m in NUMBER.findall(str(fact))}
    errors = []

    def evidence(label, item):
        ev = item.get('evidence') if isinstance(item, dict) else None
        ev = [ev] if isinstance(ev, str) else (ev or [])
        if not ev:
            errors.append(f'{label}: no evidence')
        for e in ev:
            if norm(e) not in text:
                errors.append(f'{label}: evidence not found in transcript: "{e[:60]}"')

    def numbers(label, copy):
        for m in NUMBER.findall(copy or ''):
            if digits(m) and digits(m) not in allowed:
                errors.append(f'{label}: number {m} was not said in the transcript and is not an approved fact')

    if plan.get('approved') is not True:
        errors.append('plan is not approved')
    for i, t in enumerate(plan.get('titles', [])):
        item = t if isinstance(t, dict) else {'text': t}
        evidence(f'title {i + 1}', item); numbers(f'title {i + 1}', item.get('text', ''))
    d = plan.get('description') or {}
    if d.get('text'):
        evidence('description', d); numbers('description', d['text'])
    prev = -1.0
    for i, c in enumerate(plan.get('chapters', [])):
        label = f'chapter {i + 1}'
        if not str(c.get('title', '')).strip():
            errors.append(f'{label}: missing title')
        start = float(c.get('start', -1))
        if i == 0 and start != 0:
            errors.append('chapter 1 must start at 0')
        if not 0 <= start <= duration or start <= prev:
            errors.append(f'{label}: start {start} is out of order or outside the video')
        prev = start
        evidence(label, c); numbers(label, c.get('title', ''))
    for i, post in enumerate(plan.get('posts', [])):
        if post.get('text'):
            evidence(f'post {i + 1}', post); numbers(f'post {i + 1}', post['text'])
    for i, e in enumerate(plan.get('emails', [])):
        if e.get('body'):
            evidence(f'email {i + 1}', e); numbers(f'email {i + 1}', e.get('subject', '') + ' ' + e['body'])
    b = plan.get('blog_outline') or {}
    for i, s in enumerate(b.get('sections', [])):
        if s.get('heading'):
            evidence(f'blog section {i + 1}', s); numbers(f'blog section {i + 1}', s['heading'] + ' ' + ' '.join(s.get('points', [])))
    return errors


def export(plan, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    titles = [t['text'] if isinstance(t, dict) else t for t in plan.get('titles', [])]
    chapters = '\n'.join(f'{stamp(c["start"])} {c["title"]}' for c in plan.get('chapters', []))
    desc = (plan.get('description') or {}).get('text', '')
    files = {
        'youtube.md': '# YouTube\n\n## Title options\n\n' + '\n'.join(f'- {t}' for t in titles) + f'\n\n## Description\n\n{desc}\n\n## Chapters\n\n{chapters}\n',
        'chapters.txt': chapters + '\n',
        'social.md': '# Social posts\n\n' + '\n\n'.join(f'## {p.get("platform", "post").title()}\n\n{p["text"]}' for p in plan.get('posts', []) if p.get('text')) + '\n',
        'emails.md': '# Emails\n\n' + '\n\n'.join(f'## {e.get("subject", "")}\n\n{e["body"]}' for e in plan.get('emails', []) if e.get('body')) + '\n',
    }
    b = plan.get('blog_outline') or {}
    if b.get('title'):
        files['blog-outline.md'] = f'# {b["title"]}\n\n' + '\n'.join(f'## {s["heading"]}\n\n' + '\n'.join(f'- {x}' for x in s.get('points', [])) + '\n' for s in b.get('sections', []) if s.get('heading'))
    for name, body in files.items():
        (out / name).write_text(body, encoding='utf-8')
    with (out / 'posts.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['platform', 'text', 'evidence'])
        for p in plan.get('posts', []):
            if p.get('text'):
                ev = p.get('evidence')
                w.writerow([p.get('platform', ''), p['text'], ' | '.join([ev] if isinstance(ev, str) else ev or [])])
    (out / 'content.json').write_text(json.dumps({**plan, 'published': False}, indent=2), encoding='utf-8')
    return sorted(list(files) + ['posts.csv', 'content.json'])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('draft'); d.add_argument('transcript'); d.add_argument('plan')
    e = sub.add_parser('export'); e.add_argument('transcript'); e.add_argument('plan'); e.add_argument('output')
    a = p.parse_args(argv)
    words = json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words']
    if a.cmd == 'draft':
        if Path(a.plan).exists():
            raise SystemExit(f'{a.plan} exists; not overwriting')
        plan = draft(words)
        Path(a.plan).write_text(json.dumps(plan, indent=2), encoding='utf-8')
        print(f'Draft with {len(plan["chapters"])} chapter breaks and {len(plan["quote_candidates"])} quote candidates. Titles and copy still need writing.')
        return
    plan = json.loads(Path(a.plan).read_text(encoding='utf-8'))
    errors = check(plan, words)
    if errors:
        print('\n'.join(errors))
        raise SystemExit(1)
    print('Exported for review, not published: ' + ', '.join(export(plan, a.output)))


if __name__ == '__main__':
    main()
