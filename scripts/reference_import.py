"""Creator research and reference importer.

`metrics` turns an analytics export you are allowed to use (CSV or JSON) into the rows that
outlier_report.py reads. `fetch` does the same from an API endpoint you are authorized to call:
you supply the URL and name the environment variable holding your token. There is no scraper and
no built-in platform connector, so nothing is collected that you did not point it at.
`style` samples a local reference video and records its palette, pacing and frame shape as an
unverified style profile. It measures look and rhythm only and copies no artwork.

Usage:
  python scripts/reference_import.py metrics export.csv rows.json --creator "Name" --format carousel [--min-age-days 7]
  python scripts/reference_import.py fetch https://api.example.com/posts rows.json --creator "Name" --format reel --token-env MY_API_TOKEN
  python scripts/reference_import.py style public/reference.mp4 profiles/reference-NAME.json
  python scripts/outlier_report.py rows.json
"""
import argparse, csv, datetime, json, os, re, subprocess, tempfile, urllib.parse, urllib.request
from pathlib import Path

ALIASES = {
    'id': ('id', 'post_id', 'video_id', 'url', 'permalink', 'link'),
    'likes': ('likes', 'like_count', 'reactions', 'favorites'),
    'comments': ('comments', 'comment_count', 'replies'),
    'date': ('date', 'published', 'published_at', 'posted_at', 'created_at', 'timestamp'),
    'format': ('format', 'type', 'media_type', 'post_type'),
    'views': ('views', 'view_count', 'impressions', 'plays'),
}


def pick(row, field):
    low = {str(k).strip().lower().replace(' ', '_'): v for k, v in row.items()}
    for name in ALIASES[field]:
        if low.get(name) not in (None, ''):
            return low[name]
    return None


def number(v):
    try:
        return int(float(str(v).replace(',', '')))
    except (TypeError, ValueError):
        return 0


def parse_date(v):
    if v in (None, ''):
        return None
    s = str(v).strip()
    if re.fullmatch(r'\d{10}(\d{3})?', s):
        return datetime.datetime.fromtimestamp(int(s[:10]), datetime.timezone.utc)
    try:
        d = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def normalize(rows, creator, fmt, min_age_days=7, source='', now=None):
    """Map raw rows to outlier rows. A post is comparable only if it matches the format and is old enough to have settled."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out, seen = [], set()
    for r in rows:
        pid = pick(r, 'id')
        if pid in (None, '') or str(pid) in seen:
            continue
        seen.add(str(pid))
        date, kind = parse_date(pick(r, 'date')), str(pick(r, 'format') or fmt).strip().lower()
        age = (now - date).days if date else None
        out.append({'id': str(pid), 'creator': creator, 'likes': number(pick(r, 'likes')), 'comments': number(pick(r, 'comments')), 'views': number(pick(r, 'views')),
                    'format': kind, 'age_days': age, 'comparable': kind == fmt.lower() and age is not None and age >= min_age_days, 'source': source})
    return out


def read_rows(path):
    path = Path(path)
    if path.suffix.lower() == '.csv':
        with path.open(newline='', encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    data = json.loads(path.read_text(encoding='utf-8'))
    return unwrap(data)


def unwrap(data):
    if isinstance(data, list):
        return data
    for key in ('data', 'items', 'posts', 'results', 'rows'):
        if isinstance(data.get(key), list):
            return data[key]
    raise SystemExit('Expected a list of posts, or an object with data, items, posts, results or rows')


def fetch(url, token_env=None, timeout=30):
    u = urllib.parse.urlparse(url)
    local = u.hostname in ('localhost', '127.0.0.1', '::1')
    if u.scheme != 'https' and not (u.scheme == 'http' and local):
        raise SystemExit('Use an https URL')
    headers = {'Accept': 'application/json', 'User-Agent': 'lead-venture-video-engine reference importer'}
    if token_env:
        token = os.environ.get(token_env)
        if not token:
            raise SystemExit(f'Environment variable {token_env} is not set')
        headers['Authorization'] = 'Bearer ' + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as resp:
        return unwrap(json.loads(resp.read().decode('utf-8')))


def style_profile(video, samples=12):
    """Measure a reference video's palette, pacing and shape. Returns an unverified style profile."""
    from PIL import Image
    meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)], text=True))
    v = next(s for s in meta['streams'] if s['codec_type'] == 'video')
    duration = float(meta['format']['duration'])
    scene = subprocess.run(['ffmpeg', '-v', 'info', '-i', str(video), '-vf', "select='gt(scene,0.3)',showinfo", '-an', '-f', 'null', '-'], capture_output=True, text=True)
    cuts = len(re.findall(r'pts_time:', scene.stderr))
    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', f'fps={samples}/{max(duration, 0.1):.3f},scale=160:-2', '-frames:v', str(samples), str(Path(tmp) / 'f-%03d.png')], check=True)
        for f in sorted(Path(tmp).glob('f-*.png')):
            with Image.open(f) as im:
                q = im.convert('RGB').quantize(6)
                pal = q.getpalette()
                for n, idx in q.getcolors():
                    rgb = tuple(c // 24 * 24 for c in pal[idx * 3:idx * 3 + 3])
                    counts[rgb] = counts.get(rgb, 0) + n
    total = sum(counts.values()) or 1
    palette = [{'hex': '#%02x%02x%02x' % rgb, 'share': round(n / total, 3)} for rgb, n in sorted(counts.items(), key=lambda kv: -kv[1])[:6]]
    w, h = int(v['width']), int(v['height'])
    return {'id': 'reference-' + re.sub(r'[^a-z0-9]+', '-', Path(video).stem.lower()).strip('-'), 'description': 'Measured from a local reference video. Look and rhythm only; no artwork copied.',
            'frame': {'width': w, 'height': h, 'orientation': 'vertical' if h > w else 'square' if h == w else 'landscape'},
            'pacing': {'duration_seconds': round(duration, 2), 'detected_cuts': cuts, 'average_shot_seconds': round(duration / (cuts + 1), 2)},
            'palette': palette, 'typography': {'heading': 'not detected; identify by eye'}, 'motion': [], 'verified': False,
            'note': 'Cut detection uses a scene-change threshold and can miss soft transitions. Confirm by watching the reference.'}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    for name in ('metrics', 'fetch'):
        s = sub.add_parser(name)
        s.add_argument('source'); s.add_argument('output'); s.add_argument('--creator', required=True); s.add_argument('--format', required=True)
        s.add_argument('--min-age-days', type=int, default=7)
        if name == 'fetch':
            s.add_argument('--token-env')
    st = sub.add_parser('style'); st.add_argument('video'); st.add_argument('output')
    a = p.parse_args(argv)
    if a.cmd == 'style':
        if Path(a.output).exists():
            raise SystemExit(f'{a.output} exists; not overwriting')
        Path(a.output).write_text(json.dumps(style_profile(a.video), indent=2))
        print('Style profile written, unverified. Review it against the reference.')
        return
    raw = read_rows(a.source) if a.cmd == 'metrics' else fetch(a.source, a.token_env)
    label = Path(a.source).name if a.cmd == 'metrics' else urllib.parse.urlparse(a.source).hostname
    rows = normalize(raw, a.creator, a.format, a.min_age_days, source=str(label))
    Path(a.output).write_text(json.dumps(rows, indent=2))
    print(f'{len(rows)} posts imported, {sum(r["comparable"] for r in rows)} comparable. Use only data you are authorized to use.')


if __name__ == '__main__':
    main()
