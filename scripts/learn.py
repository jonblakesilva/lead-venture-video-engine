"""Learn from results: record what you posted, add the numbers, and let the next run use what worked.

Nothing here is guessed. Numbers come from you: a platform's own export file, or typed in. The
learner only changes a default when there is enough data, and it says how much data it used.

Files live in learn/ (never committed):
  posts.jsonl    one line per post you made, with what kind of post it was
  results.jsonl  the numbers for each post
  learned.json   the defaults run.py reads

Results are kept per brand, so one client's numbers never set another client's defaults. The brand that
was in use before brands were kept apart keeps the files directly in learn/. Every other brand has its own
folder, learn/brands/ID/. A run's posts and numbers always go to the brand the run was made for. Add
--brand ID before the command to read or report another brand. Without it the active brand is meant.

Usage:
  python scripts/learn.py log out/runs/NAME                 record the posts of a run (run.py does this for you)
  python scripts/learn.py add --post short-01 --run NAME --platform instagram --views 1800 --likes 60 --comments 4 --shares 9 [--saves 3] [--watch 46]
  python scripts/learn.py import export.csv [--platform youtube]    read a platform's export file
  python scripts/learn.py report                            show what is working and write learned.json
  python scripts/learn.py retention retention.csv out/runs/NAME/work/edited.json   find the words where people leave
"""
import argparse, csv, datetime, json, math, os, re, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get('LEARN_HOME') or ROOT / 'learn')  # LEARN_HOME lets tests and trial runs keep away from your real numbers
COUNTS = ('views', 'likes', 'comments', 'shares', 'saves')
ALIASES = {
    'views': ['views', 'plays', 'video views', 'impressions', 'reach', 'accounts reached', 'video plays', '3-second video views'],
    'likes': ['likes', 'reactions', 'like count'], 'comments': ['comments', 'comment count'],
    'shares': ['shares', 'share count', 'reposts'], 'saves': ['saves', 'saved', 'bookmarks'],
    'watch': ['average percentage viewed (%)', 'average percentage viewed', 'avg watch %', 'avg_watch_pct', 'watch', 'average watch percentage', 'watched full video (%)'],
    'text': ['title', 'video title', 'description', 'caption', 'post', 'post text', 'content', 'permalink title'],
    'post': ['post', 'post id', 'id', 'clip'], 'run': ['run'], 'platform': ['platform', 'network', 'account type'],
    'date': ['publish time', 'published', 'date', 'video publish time', 'post time', 'created'],
}
DIMENSIONS = ('kind', 'look', 'style', 'variant', 'hook', 'length', 'hour', 'day')
MIN_POSTS = 5      # posts needed on a choice before it can win
MIN_VIEWS = 200    # a post with fewer views than this tells us nothing yet
LEAD = 1.15        # a winner must beat the runner-up by 15%


BRAND = None       # the brand whose results are read and written. None: LVVE_BRAND from the environment, else the active brand
BRAND_ROOT = None  # the project folder that brand lives in. None: this one


def use_brand(brand, root=None):
    """From now on read and write this brand's results. run.py calls this with the brand a run was started with."""
    global BRAND, BRAND_ROOT
    BRAND, BRAND_ROOT = (str(brand) if brand else None), root


def home(brand=None):
    """The folder one brand's results live in. Results from before brands were kept apart belong to one brand
    (white_label.owner) and stay where they are, directly in learn/."""
    brand = brand or BRAND or os.environ.get('LVVE_BRAND', '').strip()
    try:
        import white_label
        root = BRAND_ROOT or ROOT
        brand = brand or white_label.active_id(root)
        if brand and brand != white_label.owner(root) and white_label.BRAND_ID.fullmatch(brand):
            return HOME / 'brands' / brand
    except ImportError:
        pass
    return HOME


def rows(name, brand=None):
    path = home(brand) / name
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def append(name, items, brand=None):
    home(brand).mkdir(parents=True, exist_ok=True)
    with open(home(brand) / name, 'a') as f:
        for item in items:
            f.write(json.dumps(item) + '\n')


def norm(text):
    return re.sub(r'[^a-z0-9]+', ' ', str(text).lower()).strip()


def hook_type(text):
    first = re.split(r'(?<=[.!?])\s', str(text).strip())[0].lower()
    if re.search(r'\b(stop|don.t|never|mistake|wrong|backwards|worst|quit|nobody)\b', first):
        return 'warning'
    if first.endswith('?') or re.match(r'(who|what|why|how|when|do|does|is|are|can|want|ever)\b', first):
        return 'question'
    if re.search(r'\d', first):
        return 'number'
    if re.match(r"(you|your|if you|you're)\b", first):
        return 'you'
    return 'statement'


def band(seconds):
    return None if not seconds else 'under 20s' if seconds < 20 else '20-35s' if seconds < 35 else '35-60s' if seconds <= 60 else 'over 60s'


def features(post, meta):
    when = post.get('when') or ''
    hour = day = None
    try:
        t = datetime.datetime.fromisoformat(when)
        hour, day = f'{t.hour:02d}:00', t.strftime('%a')
    except (ValueError, TypeError):
        pass
    kind = post.get('kind') or str(post['id']).rsplit('-', 1)[0]
    video = kind in ('short', 'long')
    # variant: which of the three styles of a short was posted (run.py --variations 3). None when the short was made in one style.
    return {'kind': kind, 'look': None if video else meta.get('template'), 'style': meta.get('style') if kind == 'short' else None,
            'variant': (post.get('variant') or None) if kind == 'short' else None,
            'hook': hook_type(post.get('title') or post.get('text') or ''), 'length': band(post.get('seconds')) if video else None, 'hour': hour, 'day': day}


def log(run):
    run = Path(run)
    schedule = json.loads((run / 'schedule.json').read_text())
    meta = schedule.get('made_with') or {}
    try:  # a run's posts are recorded under the brand the run was made for, whichever brand is active now
        import white_label
        made_for = white_label.run_brand(run)
    except (ImportError, ValueError):
        made_for = ''
    if made_for:
        use_brand(made_for, BRAND_ROOT)
    known = {(p['run'], p['post']) for p in rows('posts.jsonl')}
    fresh = [{'run': run.name, 'post': p['id'], 'text': p.get('text', '')[:200], 'title': p.get('title', ''), 'platforms': p.get('platforms', []),
              'when': p.get('when'), **features(p, meta)} for p in schedule['posts'] if p.get('include', True) and (run.name, p['id']) not in known]
    append('posts.jsonl', fresh)
    print(f'Recorded {len(fresh)} post(s) from {run.name}')
    return fresh


def clean(r):
    out = {'run': str(r.get('run') or '').strip(), 'post': str(r['post']).strip(), 'platform': str(r.get('platform') or 'unknown').strip().lower()}
    for k in COUNTS:
        v = r.get(k)
        out[k] = int(float(str(v).replace(',', ''))) if v not in (None, '') else 0
        if out[k] < 0:
            raise ValueError(f'{k} cannot be negative')
    w = r.get('watch')
    out['watch'] = float(str(w).rstrip('%')) if w not in (None, '') else None
    if out['watch'] is not None and not 0 <= out['watch'] <= 100:
        raise ValueError('watch must be a percentage from 0 to 100')
    out['recorded_at'] = r.get('recorded_at') or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    return out


def match(text, posts):
    """Find the post an export row belongs to, by its opening words."""
    key = norm(text)[:60]
    if len(key) < 12:
        return None
    for p in reversed(posts):
        for mine in (norm(p.get('title', '')), norm(p.get('text', ''))):
            if len(mine) >= 12 and (mine[:40] == key[:40] or key[:30] in mine or mine[:30] in key):
                return p
    return None


def import_csv(path, platform=None):
    posts = rows('posts.jsonl')
    with open(path, newline='', encoding='utf-8-sig') as f:
        data = list(csv.DictReader(f))
    if not data:
        raise SystemExit('The file has no rows')
    heads = {}
    for h in data[0]:
        if isinstance(h, str) and norm(h):  # a row longer than the header leaves a None key
            heads.setdefault(norm(h), h)
    col = {k: next((heads[norm(a)] for a in names if norm(a) in heads), None) for k, names in ALIASES.items()}
    if not col['views']:
        raise SystemExit('No views column found. Columns seen: ' + ', '.join(str(h) for h in data[0] if h))
    texts = list(dict.fromkeys(heads[norm(a)] for a in ALIASES['text'] if norm(a) in heads))
    added, missed = [], 0
    for r in data:
        post = None
        if col['post'] and col['run'] and r.get(col['run']):
            post = next((p for p in posts if p['post'] == str(r.get(col['post']) or '').strip() and p['run'] == str(r[col['run']]).strip()), None)
        for t in texts:  # the title can be blank while the caption is filled in
            post = post or match(r.get(t) or '', posts)
        if not post:
            missed += 1
            continue
        try:
            added.append(clean({'run': post['run'], 'post': post['post'], 'platform': platform or (r.get(col['platform']) if col['platform'] else None),
                                **{k: r.get(col[k]) for k in (*COUNTS, 'watch') if col[k]}}))
        except ValueError:
            missed += 1
    append('results.jsonl', added)
    print(f'Matched {len(added)} row(s) to your posts. {missed} row(s) did not match a post made here.')
    return added


def latest(results):
    best = {}
    for r in results:
        key = (r['run'], r['post'], r['platform'])
        if key not in best or r['recorded_at'] >= best[key]['recorded_at']:
            best[key] = r
    return list(best.values())


def engagement(r):
    return (r['likes'] + r['comments'] + 2 * r['shares'] + 2 * r['saves']) / r['views'] if r['views'] else 0.0


def scored(min_views=MIN_VIEWS):
    """Each result scored against the usual result on its own platform, so 1.0 means typical."""
    posts = {(p['run'], p['post']): p for p in rows('posts.jsonl')}
    results = [r for r in latest(rows('results.jsonl')) if r['views'] >= min_views and (r['run'], r['post']) in posts]
    by = {}
    for r in results:
        by.setdefault(r['platform'], []).append(r)
    out = []
    for platform, group in by.items():
        mv = statistics.median(r['views'] for r in group) or 1
        me = statistics.median(engagement(r) for r in group) or 0
        mw = [r['watch'] for r in group if r['watch'] is not None]
        mw = statistics.median(mw) if mw else None
        for r in group:
            parts = [r['views'] / mv] + ([engagement(r) / me] if me else []) + ([r['watch'] / mw] if mw and r['watch'] is not None else [])
            score = math.exp(sum(math.log(max(p, .05)) for p in parts) / len(parts))
            out.append({**posts[(r['run'], r['post'])], 'platform': platform, 'score': score, 'views': r['views']})
    return out


def per_post(data):
    """One line per post. A post sent to four platforms is one post, scored as the average of its platforms."""
    by = {}
    for d in data:
        by.setdefault((d['run'], d['post']), []).append(d)
    return [{**g[0], 'platform': '+'.join(sorted(d['platform'] for d in g)), 'views': sum(d['views'] for d in g),
             'score': math.exp(sum(math.log(max(d['score'], .05)) for d in g) / len(g))} for g in by.values()]


def learn(min_posts=MIN_POSTS, min_views=MIN_VIEWS, write=True):
    data = per_post(scored(min_views))
    learned = {'updated': datetime.date.today().isoformat(), 'posts_counted': len(data), 'rules': {'min_posts': min_posts, 'min_views': min_views, 'lead': LEAD}, 'picks': {}, 'evidence': {}}
    for dim in DIMENSIONS:
        groups = {}
        for d in data:
            if d.get(dim):
                groups.setdefault(d[dim], []).append(d['score'])
        # Pull small groups toward "typical" so three lucky posts cannot win.
        table = sorted(({'value': v, 'posts': len(s), 'score': round((sum(s) + 3) / (len(s) + 3), 3)} for v, s in groups.items()), key=lambda t: -t['score'])
        learned['evidence'][dim] = table
        ready = [t for t in table if t['posts'] >= min_posts]
        if len(ready) >= 2 and ready[0]['score'] >= ready[1]['score'] * LEAD:
            learned['picks'][dim] = {'value': ready[0]['value'], 'over': ready[1]['value'], 'by': round(ready[0]['score'] / ready[1]['score'], 2), 'posts': ready[0]['posts']}
    tested = {dim: {t['value']: t['posts'] for t in learned['evidence'][dim]} for dim in DIMENSIONS}
    learned['tested'] = tested
    if write:
        home().mkdir(parents=True, exist_ok=True)
        (home() / 'learned.json').write_text(json.dumps(learned, indent=1) + '\n')
    return learned


def advice(options, runs_so_far):
    """What run.py should use. options: {'look': [...], 'style': [...], 'variant': [...]}. Every fourth run tries the least-tested choice."""
    path = home() / 'learned.json'
    if not path.exists():
        return {}, []
    try:
        learned = json.loads(path.read_text())
    except ValueError:
        return {}, []
    if not isinstance(learned, dict):
        return {}, []
    picks = {d: {'over': 'the next choice', 'by': '?', 'posts': '?', **p} for d, p in (learned.get('picks') or {}).items() if isinstance(p, dict) and p.get('value')}
    use, why = {}, []
    explore = runs_so_far % 4 == 3
    for dim, values in options.items():
        pick = picks.get(dim)
        tested = (learned.get('tested') or {}).get(dim) or {}
        if explore and pick:
            least = min(values, key=lambda v: tested.get(v, 0))
            if least != pick['value']:
                use[dim] = least
                why.append(f'{dim}: trying "{least}" this time (only {tested.get(least, 0)} post(s) so far) so the comparison stays fair')
                continue
        if pick and pick['value'] in values:
            use[dim] = pick['value']
            why.append(f'{dim}: "{pick["value"]}" has beaten "{pick["over"]}" by {pick["by"]}x across {pick["posts"]} posts')
    hour = picks.get('hour')
    if hour and not explore and re.fullmatch(r'\d\d:\d\d', str(hour['value'])):
        use['hour'] = hour['value']
        why.append(f'time: {hour["value"]} has beaten {hour["over"]} by {hour["by"]}x across {hour["posts"]} posts')
    return use, why


def report():
    learned = learn()
    print(f'{learned["posts_counted"]} post result(s) with at least {MIN_VIEWS} views.\n')
    names = {'kind': 'Kind of post', 'look': 'Carousel and quote look', 'style': 'Shorts style', 'variant': 'Shorts variation (educational, energy, premium)', 'hook': 'Opening line', 'length': 'Video length', 'hour': 'Posting hour', 'day': 'Day'}
    for dim in DIMENSIONS:
        table = learned['evidence'][dim]
        if not table:
            continue
        print(names[dim])
        for t in table:
            print(f'  {t["value"]:<12} {t["posts"]:>3} post(s)   {t["score"]:.2f}x typical')
        pick = learned['picks'].get(dim)
        print(f'  -> Using "{pick["value"]}" from now on.\n' if pick else f'  -> No clear winner yet (needs {MIN_POSTS}+ posts on two choices and a {round((LEAD - 1) * 100)}% lead).\n')
    return learned


def retention(csv_path, transcript, top=5):
    """Find where viewers leave. The CSV needs a time column (seconds, m:ss or % of video) and a % still watching column."""
    with open(csv_path, newline='', encoding='utf-8-sig') as f:
        data = list(csv.DictReader(f))
    heads = [h for h in (data[0] if data else []) if h]
    if len(heads) < 2:
        raise SystemExit('The retention file needs a time column and a % still watching column, with at least one row')
    tcol = next((h for h in heads if re.search(r'position|time|second|elapsed', h, re.I)), heads[0])
    rcol = next((h for h in heads if re.search(r'retention|watch|audience|viewers|%', h, re.I) and h != tcol), heads[1])
    t = json.loads(Path(transcript).read_text())
    words = t.get('words') or [w for s in t.get('scenes', []) for w in s['words']]
    total = max(w['end'] for w in words)

    def seconds(v):
        v = str(v).strip()
        if ':' in v:
            parts = [float(x) for x in v.split(':')]
            return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
        return float(v.rstrip('%')) * total / 100 if v.endswith('%') or 'position' in tcol.lower() or '%' in tcol else float(v)

    pts = sorted((seconds(r[tcol]), float(str(r[rcol]).rstrip('%'))) for r in data if r[tcol] not in ('', None) and r[rcol] not in ('', None))
    drops = sorted(((a[1] - b[1]) / max(b[0] - a[0], .5), a[0], b[0], a[1], b[1]) for a, b in zip(pts, pts[1:]) if a[0] > 1)
    out = []
    for rate, a, b, was, now in reversed(drops[-top:]):
        said = ' '.join(w['text'] for w in words if a - 1 <= w['start'] <= min(b, a + 7))
        out.append({'from': round(a, 1), 'to': round(b, 1), 'lost': round(was - now, 1), 'said': said})
        print(f'{int(a // 60)}:{a % 60:04.1f}  lost {was - now:.1f} points while you said: "{said}"')
    first = next((p for p in pts if p[0] >= 3), None)
    if first:
        print(f'\nStill watching at 3 seconds: {first[1]:.0f}%. ' + ('The opening is holding people.' if first[1] >= 70 else 'The first line is losing people. Try a different hook.'))
    home().mkdir(parents=True, exist_ok=True)
    (home() / 'retention-notes.json').write_text(json.dumps({'video': str(transcript), 'drops': out}, indent=1) + '\n')
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--brand', help='Whose results to use. Default: the active brand. A run always uses the brand it was made for.')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('log').add_argument('run')
    a = sub.add_parser('add')
    a.add_argument('--post', required=True); a.add_argument('--run', required=True); a.add_argument('--platform', required=True)
    for k in COUNTS:
        a.add_argument('--' + k, type=int, default=0)
    a.add_argument('--watch', type=float)
    i = sub.add_parser('import'); i.add_argument('csv'); i.add_argument('--platform')
    sub.add_parser('report')
    r = sub.add_parser('retention'); r.add_argument('csv'); r.add_argument('transcript')
    args = p.parse_args(argv)
    if args.brand:
        use_brand(args.brand)
    if args.cmd == 'log':
        log(args.run)
    elif args.cmd == 'add':
        if not args.brand and (ROOT / 'out' / 'runs' / args.run).is_dir():
            try:
                import white_label
                use_brand(white_label.run_brand(ROOT / 'out' / 'runs' / args.run) or None)
            except (ImportError, ValueError):
                pass
        if not any(q['run'] == args.run and q['post'] == args.post for q in rows('posts.jsonl')):
            raise SystemExit('That post is not recorded. Run: learn.py log out/runs/' + args.run)
        append('results.jsonl', [clean(vars(args))])
        print('Saved')
    elif args.cmd == 'import':
        import_csv(args.csv, args.platform)
    elif args.cmd == 'report':
        report()
    elif args.cmd == 'retention':
        retention(args.csv, args.transcript)


if __name__ == '__main__':
    main()
