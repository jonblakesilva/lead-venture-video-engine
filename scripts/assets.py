"""Reusable asset library: one folder of images and clips you use again and again.

Everything lands in public/library/ (never committed) with one manifest, public/library/library.json.
Each item records where it came from, who owns it and whether it is cleared for use. Only cleared
items are handed to the editing tools.

Usage:
  python scripts/assets.py sync library.sources.json      pull every source listed in the file
  python scripts/assets.py find calendar booked           search by word
  python scripts/assets.py sheet                          write out/library.html to browse it
  python scripts/assets.py approve GROUP_OR_PATH [...]    clear items after you have checked them
  python scripts/assets.py hold GROUP_OR_PATH [...]       take items back out of use
  python scripts/assets.py export [words] [-o file.json]  cleared items for support.py --assets
  python scripts/assets.py pick "what the speaker says"   best cleared matches for a sentence

Source file (see examples/library.sources.json):
  {"folders": [{"path": "../site/public/images", "group": "site", "match": "field-service*", ...}],
   "urls":    [{"url": "https://...", "name": "offer stack", "group": "offer", ...}],
   "pages":   [{"url": "https://yoursite.com/pricing", "group": "pages", "name": "pricing page"}]}
Each entry can set source, license, approved, tags and note. Items are held back unless approved is true.
"""
import argparse, fnmatch, hashlib, html, json, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / 'public' / 'library'
MANIFEST = LIB / 'library.json'
STILLS = {'.png', '.jpg', '.jpeg', '.webp'}
CLIPS = {'.mp4', '.mov', '.m4v'}
STOP = set('a an the and or of for to in on at by with from is it this that my our your new final copy edit image img photo pic screenshot screencapture tool file png jpg jpeg webp mp4 x full v1 v2 px'.split())
# Words people say out loud -> words that show up in file names.
ALSO = {
    'calendar': ['booked', 'schedule', 'appointment', 'appointments', 'booking'],
    'pipeline': ['crm', 'leads', 'deals', 'opportunities', 'stages'],
    'crm': ['pipeline', 'contacts', 'inbox', 'leads'],
    'inbox': ['messages', 'texts', 'conversations', 'reply'],
    'review': ['reviews', 'stars', 'google', 'reputation'],
    'reviews': ['review', 'stars', 'google', 'reputation'],
    'field': ['app', 'jobs', 'estimates', 'invoices', 'crew', 'dispatch'],
    'service': ['jobs', 'estimates', 'invoices'],
    'pricing': ['price', 'cost', 'plans', 'offer', 'month'],
    'offer': ['pricing', 'stack', 'bonus', 'guarantee', 'deal'],
    'website': ['site', 'homepage', 'pages', 'design', 'portfolio'],
    'portfolio': ['website', 'site', 'client', 'examples'],
    'voice': ['ai', 'phone', 'calls', 'answer', 'receptionist'],
    'conversation': ['ai', 'chat', 'text', 'reply', 'bot'],
    'case': ['results', 'proof', 'client', 'study'],
    'testimonial': ['proof', 'client', 'review', 'results'],
    'book': ['booked', 'solid', 'playbook', 'guide'],
    'missed': ['call', 'text', 'back', 'phone'],
    'seo': ['google', 'rank', 'search', 'maps'],
    'social': ['posts', 'planner', 'facebook', 'instagram'],
    'mobile': ['phone', 'app'],
}


def words(text):
    return [w for w in re.findall(r'[a-z][a-z0-9]+|\d+k?', str(text).lower().replace('_', ' ').replace('-', ' ')) if w not in STOP and not re.fullmatch(r'\d{3,}', w)]


def tags_for(name, extra=()):
    base = list(dict.fromkeys(list(extra) + words(name)))
    more = [m for w in base for m in ALSO.get(w, [])]
    return list(dict.fromkeys(base + more))[:24]


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')[:70] or 'item'


def load():
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []


def save(items):
    LIB.mkdir(parents=True, exist_ok=True)
    items = sorted(items, key=lambda i: (i['group'], i['path']))
    MANIFEST.write_text(json.dumps(items, indent=1) + '\n')
    return items


def store(data_or_path, name, entry, items):
    """Put one file in the library. Stills become WebP no wider than 2000px. Returns the item or None."""
    from PIL import Image, ImageOps
    group = slug(entry.get('group') or 'misc')
    suffix = Path(str(name)).suffix.lower()
    src = Path(data_or_path)
    folder = LIB / group
    folder.mkdir(parents=True, exist_ok=True)
    stem = slug(Path(str(entry.get('name') or name)).stem if Path(str(entry.get('name') or name)).suffix.lower() in STILLS | CLIPS else entry.get('name') or Path(str(name)).stem)
    digest = hashlib.sha1(src.read_bytes()).hexdigest()[:12]
    if any(i.get('hash') == digest for i in items):
        return None
    taken = {i['path'] for i in items}

    def free(ext):
        """A name no item owns. A file left behind by a sync that stopped early is not an item, so it is replaced."""
        out, n = folder / f'{stem}{ext}', 2
        while out.relative_to(ROOT / 'public').as_posix() in taken:
            out, n = folder / f'{stem}-{n}{ext}', n + 1
        return out

    if suffix in CLIPS:
        probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(src)], capture_output=True, text=True)
        try:
            info = json.loads(probe.stdout or '{}')
        except ValueError:
            info = {}
        stream = (info.get('streams') or [{}])[0]
        if not stream.get('width') or not stream.get('height'):  # cut short, sound only or not a video
            return None
        out = free(suffix)
        shutil.copyfile(src, out)
        size = dict(width=stream['width'], height=stream['height'], seconds=round(float(info.get('format', {}).get('duration') or 0), 1))
        kind = 'video'
    else:
        try:
            im = Image.open(src)
            im.load()
            im = ImageOps.exif_transpose(im)  # phone photos store "turned sideways" as a note, which WebP would lose
        except Exception:
            return None
        if min(im.size) < 240:
            return None
        if im.width > 2000:
            im = im.resize((2000, round(im.height * 2000 / im.width)))
        if im.height > 9000:  # very long page captures: keep the top
            im = im.crop((0, 0, im.width, 9000))
        im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
        out = free('.webp')
        im.save(out, 'WEBP', quality=88, method=6)
        size = dict(width=im.width, height=im.height)
        kind = 'image'
    ok = entry.get('approved') is True
    item = dict(
        path=out.relative_to(ROOT / 'public').as_posix(), title=entry.get('name') or Path(str(name)).stem.replace('-', ' ').replace('_', ' '),
        group=group, kind=kind, tags=tags_for(entry.get('name') or name, entry.get('tags') or [group]),
        source=entry.get('source') or 'unknown', license=entry.get('license') or ('Owned by you' if ok else 'review required'),
        approved=ok, note=entry.get('note') or ('' if ok else 'Look at it and confirm you may use it, then run: assets.py approve'),
        origin=str(entry.get('origin') or ''), hash=digest, **size)
    shape = (size.get('width') or 0) / max(size.get('height') or 1, 1)
    item['shape'] = 'tall' if shape < .8 else 'wide' if shape > 1.25 else 'square'
    items.append(item)
    save(items)  # after every item, so a sync that stops halfway picks up where it left off
    return item


def fetch(url, dest):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 asset-library'})
    part = Path(str(dest) + '.part')
    with urllib.request.urlopen(req, timeout=90) as r, open(part, 'wb') as f:
        kind = r.headers.get('Content-Type', '')
        want = r.headers.get('Content-Length')
        shutil.copyfileobj(r, f)
    if want and want.isdigit() and part.stat().st_size != int(want):
        part.unlink()
        raise OSError(f'download stopped early ({part.name})')
    os.replace(part, dest)  # only a finished download gets the real name
    return kind


def looks_like(path):
    """video or image, from the first bytes of a file already downloaded."""
    with open(path, 'rb') as f:
        head = f.read(12)
    return 'video' if head[4:8] == b'ftyp' else 'image'


def screenshot(url, dest, width=1440, height=900, full=False):
    chrome = os.environ.get('REMOTION_BROWSER_EXECUTABLE') or shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise SystemExit('Install Chrome to take page screenshots')
    tall = 5200 if full else height
    subprocess.run([chrome, '--headless=new', '--no-sandbox', '--hide-scrollbars', '--disable-gpu', f'--window-size={width},{tall}',
                    '--virtual-time-budget=9000', f'--screenshot={dest}', url], check=True, capture_output=True, timeout=120)
    if full:  # trim the empty tail below the footer
        from PIL import Image, ImageChops
        im = Image.open(dest).convert('RGB')
        last = im.getpixel((5, im.height - 1))
        box = ImageChops.difference(im, Image.new('RGB', im.size, last)).getbbox()
        if box and box[3] < im.height - 40:
            im.crop((0, 0, im.width, box[3] + 20)).save(dest)


def sync(config):
    spec = json.loads(Path(config).read_text())
    items = load()
    before = len(items)
    tmp = ROOT / 'out' / 'library-tmp'
    tmp.mkdir(parents=True, exist_ok=True)
    base = Path(config).resolve().parent
    for entry in spec.get('folders', []):
        folder = (base / entry['path']).resolve() if not Path(entry['path']).is_absolute() else Path(entry['path'])
        patterns = entry.get('match') or '*'
        patterns = patterns if isinstance(patterns, list) else [patterns]
        skip = entry.get('skip') or []
        skip = skip if isinstance(skip, list) else [skip]
        if not folder.is_dir():
            print(f'  skipped {entry["path"]}: no such folder')
            continue
        for file in sorted(folder.rglob('*') if entry.get('deep') else folder.glob('*')):
            if file.suffix.lower() not in STILLS | CLIPS or not any(fnmatch.fnmatch(file.name, p) for p in patterns) or any(fnmatch.fnmatch(file.name, p) for p in skip):
                continue
            if file.suffix.lower() in CLIPS and file.stat().st_size > 80e6:
                continue
            store(file, file.name, {**entry, 'name': None, 'origin': str(file)}, items)
    save(items)
    for entry in spec.get('urls', []):
        if any(i.get('origin') == entry['url'] for i in items):
            continue
        name = entry.get('file') or Path(entry['url'].split('?')[0].rstrip('/')).name
        dest = tmp / ('dl-' + hashlib.sha1(entry['url'].encode()).hexdigest()[:10])
        try:
            kind = fetch(entry['url'], dest) if not dest.exists() else looks_like(dest)
        except Exception as e:
            print(f'  skipped {entry["url"]}: {e}')
            continue
        if not Path(name).suffix.lower() in STILLS | CLIPS:
            name += '.mp4' if 'video' in kind else '.png'
        store(dest, name, {**entry, 'origin': entry['url']}, items)
    save(items)
    for entry in spec.get('pages', []):
        for view, w, h in (('desktop', 1440, 900), ('phone', 430, 900)):
            origin = f'{entry["url"]}#{view}' + ('-full' if entry.get('full') else '')
            if any(i.get('origin') == origin for i in items):
                continue
            dest = tmp / f'page-{slug(entry["url"])}-{view}{"-full" if entry.get("full") else ""}.png'
            try:
                if not dest.exists():
                    screenshot(entry['url'], dest, w, h, bool(entry.get('full')))
            except Exception as e:
                print(f'  skipped {entry["url"]}: {e}')
                continue
            store(dest, dest.name, {**entry, 'name': f'{entry.get("name") or slug(entry["url"])} {view}', 'origin': origin,
                                    'tags': (entry.get('tags') or []) + [view, 'page']}, items)
    items = save(items)
    print(f'Library: {len(items)} items ({len(items) - before} new), {sum(i["approved"] for i in items)} cleared for use')
    return items


def score(item, query):
    named = set(words(item['title']))
    have = set(item['tags']) | named
    return sum(2 if q in named else 1 for q in set(query) if q in have)


def find(query, items=None, cleared=False):
    asked = ' '.join(str(x) for x in query).strip()
    q = list(dict.fromkeys(words(asked)))  # a word said twice counts once
    pool = [i for i in (items if items is not None else load()) if i['approved'] or not cleared]
    if not asked:
        return pool
    hits = [(score(i, q), i) for i in pool]
    return [i for s, i in sorted(hits, key=lambda h: -h[0]) if s > 0]


def flip(targets, value):
    items = load()
    n = 0
    for i in items:
        if i['group'] in targets or i['path'] in targets or Path(i['path']).name in targets:
            if value and i['source'] in ('', 'unknown'):
                continue
            i['approved'] = value
            i['license'] = (i['license'] if i['license'] != 'review required' else 'Cleared by owner') if value else i['license']
            i['note'] = '' if value else 'Held back'
            n += 1
    save(items)
    print(f'{"Cleared" if value else "Held back"} {n} item(s)')


def sheet(out):
    items = load()
    groups = {}
    for i in items:
        groups.setdefault(i['group'], []).append(i)
    cards = []
    for g, rows in groups.items():
        cells = ''.join(
            f'<figure class="{"ok" if i["approved"] else "hold"}" data-t="{html.escape(" ".join(i["tags"]) + " " + i["title"].lower())}">'
            + (f'<video src="../public/{i["path"]}" muted preload="metadata"></video>' if i['kind'] == 'video' else f'<img loading="lazy" src="../public/{i["path"]}" alt="{html.escape(i["title"])}">')
            + f'<figcaption><b>{html.escape(i["title"])}</b><span>{"Cleared" if i["approved"] else "Check first"} · {i.get("width")}×{i.get("height")}</span><code>{html.escape(i["path"])}</code></figcaption></figure>'
            for i in rows)
        cards.append(f'<section><h2>{html.escape(g)} <small>{len(rows)}</small></h2><div class="grid">{cells}</div></section>')
    page = f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Asset library</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;margin:0;background:#F8F9FA;color:#0F1E4A}}header{{position:sticky;top:0;background:#13151D;color:#fff;padding:14px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;z-index:2}}
h1{{font-size:18px;margin:0}}input{{flex:1;min-width:200px;padding:10px 14px;border-radius:999px;border:0;font:inherit}}section{{padding:8px 20px 20px}}h2{{font-size:16px;text-transform:capitalize}}small{{opacity:.55;font-weight:400}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}}figure{{margin:0;background:#fff;border-radius:16px;overflow:hidden;border:1px solid #e3e6ec}}figure.hold{{opacity:.72}}
img,video{{width:100%;height:170px;object-fit:cover;object-position:top;display:block;background:#e9ecf1}}figcaption{{padding:10px 12px;display:grid;gap:3px}}span{{font-size:12px;color:#5b6580}}.ok span{{color:#15803d}}.hold span{{color:#C2410C}}code{{font-size:11px;color:#5b6580;word-break:break-all}}</style>
<header><h1>Asset library · {len(items)} items · {sum(i["approved"] for i in items)} cleared</h1><input placeholder="Search: calendar, reviews, pricing, website…" oninput="for(const f of document.querySelectorAll('figure'))f.hidden=!this.value.toLowerCase().split(/\\s+/).every(w=>f.dataset.t.includes(w))"></header>
{"".join(cards)}'''
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(page)
    print(f'Wrote {out}')


def export(query, out):
    rows = [dict(path=i['path'], tags=i['tags'], source=i['source'], license=i['license'], approved=True, title=i['title'])
            for i in find(query, cleared=True)]
    text = json.dumps(rows, indent=1)
    if out:
        Path(out).write_text(text + '\n')
        print(f'Wrote {len(rows)} cleared item(s) to {out}')
    else:
        print(text)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('sync').add_argument('config')
    f = sub.add_parser('find'); f.add_argument('words', nargs='*'); f.add_argument('--cleared', action='store_true')
    sub.add_parser('sheet').add_argument('--out', default=str(ROOT / 'out' / 'library.html'))
    sub.add_parser('approve').add_argument('targets', nargs='+')
    sub.add_parser('hold').add_argument('targets', nargs='+')
    e = sub.add_parser('export'); e.add_argument('words', nargs='*'); e.add_argument('-o', '--out')
    k = sub.add_parser('pick'); k.add_argument('sentence'); k.add_argument('--count', type=int, default=3)
    a = p.parse_args()
    if a.cmd == 'sync':
        sync(a.config)
    elif a.cmd == 'find':
        rows = find(a.words, cleared=a.cleared)
        for i in rows[:60]:
            print(f'{"ok  " if i["approved"] else "hold"} {i["path"]}  [{", ".join(i["tags"][:6])}]')
        print(f'{len(rows)} match(es)')
    elif a.cmd == 'sheet':
        sheet(a.out)
    elif a.cmd in ('approve', 'hold'):
        flip(set(a.targets), a.cmd == 'approve')
    elif a.cmd == 'export':
        export(a.words, a.out)
    elif a.cmd == 'pick':
        for i in find([a.sentence], cleared=True)[:a.count]:
            print(i['path'])


if __name__ == '__main__':
    main()
