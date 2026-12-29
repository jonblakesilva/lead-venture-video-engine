"""Performance tracking: record real results per clip and variation, then compare them.

Numbers come from you (typed in, or imported from a platform's own analytics export). Nothing is
fetched or estimated. The report compares variations of the same clip on engagement rate and
refuses to name a winner from too little data.

Usage:
  python scripts/performance.py add ledger.jsonl --clip clip-001 --variation energy --platform reels --views 1200 --likes 40 --comments 6 --shares 3 [--saves 2] [--watch 41.5] [--hours 48]
  python scripts/performance.py import ledger.jsonl export.csv
  python scripts/performance.py report ledger.jsonl [--min-views 300]
"""
import argparse, csv, datetime, json, statistics
from pathlib import Path

COUNTS = ('views', 'likes', 'comments', 'shares', 'saves')


def clean(row):
    out = {'clip': str(row.get('clip') or row.get('clip_id') or '').strip(), 'variation': str(row.get('variation') or '').strip(), 'platform': str(row.get('platform') or '').strip().lower()}
    if not out['clip'] or not out['variation'] or not out['platform']:
        raise ValueError('clip, variation and platform are required')
    for k in COUNTS:
        v = row.get(k)
        out[k] = int(float(v)) if v not in (None, '') else 0
        if out[k] < 0:
            raise ValueError(f'{k} cannot be negative')
    for k, name in (('watch', 'avg_watch_pct'), ('hours', 'hours_live')):
        v = row.get(k, row.get(name))
        out[name] = float(v) if v not in (None, '') else None
    if out['avg_watch_pct'] is not None and not 0 <= out['avg_watch_pct'] <= 100:
        raise ValueError('watch must be a percentage from 0 to 100')
    out['recorded_at'] = row.get('recorded_at') or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    return out


def load(path):
    path = Path(path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def latest(rows):
    """Keep the newest record for each clip, variation and platform, since counts are cumulative."""
    best = {}
    for r in rows:
        key = (r['clip'], r['variation'], r['platform'])
        if key not in best or r['recorded_at'] >= best[key]['recorded_at']:
            best[key] = r
    return list(best.values())


def rate(r):
    return (r['likes'] + r['comments'] + r['shares'] + r['saves']) / r['views'] if r['views'] else 0.0


def report(rows, min_views=300):
    rows = latest(rows)
    clips = {}
    for r in rows:
        clips.setdefault((r['clip'], r['platform']), []).append(r)
    comparisons = []
    for (clip, platform), group in sorted(clips.items()):
        ranked = sorted(group, key=rate, reverse=True)
        enough = [r for r in ranked if r['views'] >= min_views]
        entry = {'clip': clip, 'platform': platform,
                 'variations': [{'variation': r['variation'], 'views': r['views'], 'engagement_rate': round(rate(r), 4), 'avg_watch_pct': r['avg_watch_pct']} for r in ranked]}
        if len(group) < 2:
            entry['result'] = 'Only one variation posted; nothing to compare.'
        elif len(enough) < len(group):
            entry['result'] = f'Not enough views yet (need {min_views} on every variation).'
        else:
            lead = rate(ranked[0]) / rate(ranked[1]) if rate(ranked[1]) else float('inf')
            entry['result'] = f'{ranked[0]["variation"]} leads on engagement rate' + (f' by {lead:.2f}x' if lead != float('inf') else '') + ('' if lead >= 1.2 else ' (within noise; treat as a tie)')
            entry['leader'] = ranked[0]['variation'] if lead >= 1.2 else None
        comparisons.append(entry)
    by_style = {}
    for r in rows:
        if r['views'] >= min_views:
            by_style.setdefault(r['variation'], []).append(rate(r))
    styles = [{'variation': k, 'posts': len(v), 'median_engagement_rate': round(statistics.median(v), 4)} for k, v in sorted(by_style.items())]
    wins = {}
    for c in comparisons:
        if c.get('leader'):
            wins[c['leader']] = wins.get(c['leader'], 0) + 1
    return {'records': len(rows), 'min_views': min_views, 'clips': comparisons, 'by_variation': styles, 'clear_wins': wins,
            'note': 'Engagement rate = (likes + comments + shares + saves) / views, from the numbers you recorded. Small samples and different posting times can explain differences; this is not a forecast.'}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    add = sub.add_parser('add'); add.add_argument('ledger')
    for name in ('clip', 'variation', 'platform'):
        add.add_argument('--' + name, required=True)
    for name in COUNTS:
        add.add_argument('--' + name, type=int, default=0)
    add.add_argument('--watch', type=float); add.add_argument('--hours', type=float)
    imp = sub.add_parser('import'); imp.add_argument('ledger'); imp.add_argument('csv')
    rep = sub.add_parser('report'); rep.add_argument('ledger'); rep.add_argument('--min-views', type=int, default=300)
    a = p.parse_args(argv)
    if a.cmd == 'report':
        print(json.dumps(report(load(a.ledger), a.min_views), indent=2))
        return
    try:
        if a.cmd == 'add':
            rows = [clean(vars(a))]
        else:
            with open(a.csv, newline='', encoding='utf-8-sig') as f:
                rows = [clean({k.strip().lower(): v for k, v in r.items()}) for r in csv.DictReader(f)]
    except ValueError as e:
        raise SystemExit(str(e))
    with open(a.ledger, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    print(f'{len(rows)} record(s) added')


if __name__ == '__main__':
    main()
