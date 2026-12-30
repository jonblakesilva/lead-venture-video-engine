"""White-label setup: create a brand profile and make it the active brand.

The engine reads one file, brand.config.json, for its name, colors and fonts. This script writes a
profile under profiles/ and, with --activate, copies it to brand.config.json so every scene and
composition renders in that brand. It checks color contrast first and lists any leftover
references to the previous brand in the source.

Usage:
  python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" [--background "#0b1020"] [--foreground "#ffffff"] [--activate]
  python scripts/white_label.py --from profiles/acme-roofing.json --activate
  python scripts/white_label.py --check
  python scripts/white_label.py --list                 every saved brand, and which one is active
  python scripts/white_label.py --use acme-roofing     make a saved brand the active one

More than one brand (clients): each brand is a profile in profiles/. Only one is active at a time, and
brand.config.json is the active one. A run remembers the brand it was started with (work/brand.json
in its folder) and makes that brand active again whenever it is carried on, so it always renders in
its own brand. Switching keeps an exact copy of the brand you leave (profiles/.state/), so coming
back to it puts brand.config.json back byte for byte. Accounts, the planner connection and results are
kept per brand, so one client's posts never go out through another client's accounts.
"""
import argparse, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r'#[0-9a-fA-F]{6}')
BRAND_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,59}')
STATE = Path('profiles') / '.state'  # exact copies of brands that were active, and which brand owns the single-brand-era data
LOGO_TYPES = {'.png': (b'\x89PNG\r\n\x1a\n',), '.jpg': (b'\xff\xd8\xff',), '.jpeg': (b'\xff\xd8\xff',), '.webp': (b'RIFF',)}
MAX_LOGO = 5 * 1024 * 1024


def lum(c):
    vals = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def build(name, accent, background='#111827', foreground='#ffffff', muted=None, heading='Inter', mono='JetBrains Mono', cta='', logo=None, url=''):
    colors = {'background': background, 'foreground': foreground, 'accent': accent, 'muted': muted or '#9aa7bd'}
    for key, value in colors.items():
        if not HEX.fullmatch(value):
            raise ValueError(f'{key} must be a hex color like #1a2b3c')
    if not name.strip():
        raise ValueError('name is required')
    problems = []
    if contrast(foreground, background) < 4.5:
        problems.append(f'foreground on background is {contrast(foreground, background):.2f}:1; text needs 4.5:1')
    if contrast(accent, background) < 3:
        problems.append(f'accent on background is {contrast(accent, background):.2f}:1; needs 3:1')
    if problems:
        raise ValueError('; '.join(problems))
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    return {'id': slug, 'name': name.strip(), 'verified': False, 'colors': colors, 'fonts': {'heading': heading, 'body': heading, 'mono': mono}, 'logo': logo, 'cta': cta, 'url': url,
            'notes': 'Inter and JetBrains Mono are bundled. Any other font must be installed on the render machine and licensed by you.'}


def activate(profile, root=ROOT):
    config = {k: profile[k] for k in ('id', 'name', 'fonts')}
    # Only the four base colors carry over. Tints are worked out from them, so no other brand's shades leak in.
    config['colors'] = {k: profile['colors'][k] for k in ('background', 'foreground', 'accent', 'muted') if k in profile['colors']}
    config['vocabulary'] = profile.get('vocabulary', {})  # names the transcriber gets wrong; never carried over from another brand
    config['fonts'].setdefault('mono', 'JetBrains Mono')
    config['cta'] = profile.get('cta', '')
    # Always written, so the previous brand's logo and address never carry over.
    config['logo'] = profile.get('logo') or ''
    config['url'] = profile.get('url') or ''
    config['handle'] = profile.get('handle') or ''
    config['cta_slide'] = profile.get('cta_slide') or 'Follow for more.'
    (root / 'brand.config.json').write_text(json.dumps(config, indent=2) + '\n')
    return config


def leftovers(root=ROOT):
    """Brand names hard-coded in source, which would survive a rebrand."""
    active = json.loads((root / 'brand.config.json').read_text())['name']
    hits = []
    for path in sorted((root / 'src').rglob('*.ts*')):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if re.search(r'lead venture', line, re.I) and active.lower() not in ('the lead venture', 'lead venture'):
                hits.append(f'{path.relative_to(root)}:{n}')
    return active, hits


# ---- more than one brand

def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', str(name).lower()).strip('-')[:60].strip('-')


def _json(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path, text):
    """Write through a temp file, so a stop halfway never leaves half a brand."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
    os.replace(tmp, path)


def active(root=ROOT):
    """The active brand: brand.config.json as data, or {}."""
    return _json(Path(root) / 'brand.config.json')


def active_id(root=ROOT):
    brand = active(root)
    return str(brand.get('id') or slug(brand.get('name') or ''))


def owner(root=ROOT):
    """The brand that owns everything saved before brands were kept apart (a flat social.accounts.json, the
    connection saved without a brand, the results in learn/). It is the brand that was active the first time a
    second brand was made active. Until then it is simply the active brand."""
    try:
        pinned = (Path(root) / STATE / 'default-brand').read_text(encoding='utf-8').strip()
    except OSError:
        pinned = ''
    return pinned if BRAND_ID.fullmatch(pinned) else active_id(root)


def _profile_files(root):
    """{brand id: profile file}. A plain profile wins over an .example one with the same id."""
    found = {}
    for f in sorted((Path(root) / 'profiles').glob('*.json'), key=lambda f: (f.name.endswith('.example.json'), f.name)):
        p = _json(f)
        if isinstance(p.get('name'), str) and p['name'].strip() and isinstance(p.get('colors'), dict):
            ident = str(p.get('id') or slug(p['name']))
            if BRAND_ID.fullmatch(ident):
                found.setdefault(ident, f)
    return found


def _record(brand, root=ROOT):
    """Where a brand's current settings live: (path, kind). kind is 'active', 'kept' (an exact copy from when it
    was last active), 'profile', or None when the brand is not known."""
    root = Path(root)
    if brand and brand == active_id(root):
        return root / 'brand.config.json', 'active'
    kept, profile = root / STATE / f'{brand}.json', _profile_files(root).get(brand)
    if BRAND_ID.fullmatch(brand or '') and kept.is_file() and (not profile or kept.stat().st_mtime >= profile.stat().st_mtime):
        return kept, 'kept'  # unless the profile was edited by hand since
    return (profile, 'profile') if profile else (None, None)


def brands(root=ROOT):
    """Every brand on this computer, the active one first: [{'id', 'name', 'accent', 'logo', 'handle', 'url', 'cta_slide', 'vocabulary', 'active'}]."""
    root = Path(root)
    now = active_id(root)
    ids = list(dict.fromkeys([*([now] if now else []), *_profile_files(root), *(f.stem for f in sorted((root / STATE).glob('*.json')) if BRAND_ID.fullmatch(f.stem))]))
    out = []
    for ident in ids:
        path, kind = _record(ident, root)
        data = _json(path) if path else {}
        if not data.get('name'):
            continue
        colors = data.get('colors') if isinstance(data.get('colors'), dict) else {}
        words = data.get('vocabulary') if isinstance(data.get('vocabulary'), dict) else {}
        text = lambda k: str(data.get(k) or '')[:200]
        out.append({'id': ident, 'name': str(data['name'])[:80], 'accent': str(colors.get('accent') or ''), 'background': str(colors.get('background') or ''),
                    'logo': text('logo'), 'handle': text('handle'), 'url': text('url'), 'cta_slide': text('cta_slide'),
                    'vocabulary': {str(k)[:80]: str(v)[:80] for k, v in list(words.items())[:200]}, 'active': ident == now})
    return out


def name_of(brand, root=ROOT):
    return next((b['name'] for b in brands(root) if b['id'] == brand), brand or 'this brand')


def leave(root=ROOT):
    """Before another brand becomes active: keep an exact copy of the one in use, and note that what was saved so far is its own."""
    root = Path(root)
    now, live = active_id(root), root / 'brand.config.json'
    if now and BRAND_ID.fullmatch(now) and live.is_file():
        if not (root / STATE / 'default-brand').is_file():
            _write(root / STATE / 'default-brand', now + '\n')
        _write(root / STATE / f'{now}.json', live.read_bytes())


def switch(brand, root=ROOT):
    """Make a saved brand the active one. Nothing is written when it already is. Returns the active config.

    The brand being left is copied exactly to profiles/.state/, so switching back restores brand.config.json byte for byte."""
    root = Path(root)
    now = active_id(root)
    if brand == now and (root / 'brand.config.json').is_file():
        return active(root)
    path, kind = _record(brand, root)
    if not path:
        raise ValueError(f'There is no brand called "{brand}" on this computer. Saved brands: ' + (', '.join(b['id'] for b in brands(root)) or 'none'))
    leave(root)
    if kind == 'kept':
        _write(root / 'brand.config.json', path.read_bytes())
        return active(root)
    profile = _json(path)
    profile.setdefault('id', brand)
    profile.setdefault('fonts', {'heading': 'Inter', 'body': 'Inter', 'mono': 'JetBrains Mono'})
    return activate(profile, root)


def parse_words(text):
    """The word list as typed, one "wrong -> right" per line, as {wrong: right}."""
    out = {}
    for n, line in enumerate(str(text or '').splitlines(), 1):
        if not line.strip():
            continue
        parts = re.split(r'\s*(?:->|=>|\u2192)\s*', line.strip(), maxsplit=1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError(f'Word list line {n} should look like: wrong words -> right words')
        if len(parts[0]) > 80 or len(parts[1]) > 80:
            raise ValueError(f'Word list line {n} is too long. Keep each side under 80 characters.')
        out[parts[0]] = parts[1]
    if len(out) > 200:
        raise ValueError('The word list can hold up to 200 lines.')
    return out


def _line(value, limit=200):
    return re.sub(r'[\x00-\x1f\x7f]+', ' ', str(value or '')).strip()[:limit]


def save_brand(fields, root=ROOT, brand=None):
    """Add a brand (brand=None) or change one. fields: name, accent, handle, url, cta_slide, vocabulary ({wrong: right} or
    "wrong -> right" lines). Only the fields given are changed. Returns the brand id. Raises ValueError with a plain message."""
    root = Path(root)
    words = fields.get('vocabulary')
    if isinstance(words, str):
        words = parse_words(words)
    if words is not None and not (isinstance(words, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in words.items())):
        raise ValueError('The word list is not readable.')
    if brand is None:
        name = _line(fields.get('name'), 80)
        accent = str(fields.get('accent') or '').strip()
        profile = build(name, accent, cta=_line(fields.get('cta')), url=_line(fields.get('url')))
        ident = profile['id']
        if not BRAND_ID.fullmatch(ident):
            raise ValueError('The name needs at least one letter or number.')
        if any(b['id'] == ident for b in brands(root)):
            raise ValueError(f'There is already a brand called "{name_of(ident, root)}". Change that one, or pick another name.')
        profile.update(handle=_line(fields.get('handle')), cta_slide=_line(fields.get('cta_slide')), vocabulary=words or {})
        _write(root / 'profiles' / f'{ident}.json', json.dumps(profile, indent=2, ensure_ascii=False) + '\n')
        return ident
    path, kind = _record(brand, root)
    if not path:
        raise ValueError('That brand is not on this computer.')
    data = _json(path)
    if 'name' in fields:
        if not _line(fields['name'], 80):
            raise ValueError('name is required')
        data['name'] = _line(fields['name'], 80)
    colors = data.setdefault('colors', {})
    if 'accent' in fields and str(fields['accent']).strip().lower() != str(colors.get('accent') or '').lower():
        accent = str(fields['accent']).strip()
        if not HEX.fullmatch(accent):
            raise ValueError('accent must be a hex color like #1a2b3c')
        background = colors.get('background') if HEX.fullmatch(str(colors.get('background') or '')) else '#111827'
        if contrast(accent, background) < 3:
            raise ValueError(f'accent on background is {contrast(accent, background):.2f}:1; needs 3:1')
        colors['accent'] = accent
        for shade in ('accentSoft', 'accentInk'):  # worked out again from the new accent
            colors.pop(shade, None)
    for key in ('handle', 'url', 'cta_slide', 'logo'):
        if key in fields:
            data[key] = _line(fields[key])
    if words is not None:
        data['vocabulary'] = words
    if kind == 'profile' and path.name.endswith('.example.json'):
        path = root / 'profiles' / f'{brand}.json'  # the example stays as it came
        data.setdefault('id', brand)
    _write(path, json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    return brand


def save_logo(brand, filename, body, root=ROOT):
    """Keep an uploaded logo at public/brand/<brand>/logo.<type> and set it on the brand. Returns the path under public/."""
    ext = Path(str(filename or '')).suffix.lower()
    if ext not in LOGO_TYPES or not any(body.startswith(m) for m in LOGO_TYPES[ext]) or (ext == '.webp' and body[8:12] != b'WEBP'):
        raise ValueError('The logo must be a PNG, JPG or WebP picture.')
    if not body or len(body) > MAX_LOGO:
        raise ValueError('The logo must be under 5 MB.')
    if not _record(brand, root)[0]:
        raise ValueError('That brand is not on this computer.')
    rel = f'brand/{brand}/logo{".jpg" if ext == ".jpeg" else ext}'
    for old in (Path(root) / 'public' / 'brand' / brand).glob('logo.*'):
        old.unlink()
    _write(Path(root) / 'public' / rel, body)
    save_brand({'logo': rel}, root, brand)
    return rel


# ---- a run and its brand

def run_brand(run):
    """The brand a run was started with: from work/brand.json, else schedule.made_with.brand, else ''. Raises ValueError when the two disagree."""
    run = Path(run)
    kept = str(_json(run / 'work' / 'brand.json').get('id') or '')
    made = _json(run / 'schedule.json').get('made_with')
    said = str(made.get('brand') or '') if isinstance(made, dict) else ''
    if kept and said and kept != said:
        raise ValueError(f'This run was started as "{kept}" but its schedule says "{said}". Nothing was sent. Make the run again for the right brand.')
    return kept or said


def _alive(pid):
    if sys.platform == 'win32' or not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def start_run(asked, name, root=ROOT):
    """Called by run.py before anything is made: settle which brand this run is in, make it the active brand, and
    remember it in the run's folder. A run carried on later goes back to its own brand. Returns the brand id ('' when no brand is set up)."""
    root = Path(root)
    name = re.sub(r'[^a-zA-Z0-9_-]+', '-', str(name or '')).strip('-').lower() or 'run'
    work = root / 'out' / 'runs' / name / 'work'
    kept = str(_json(work / 'brand.json').get('id') or '')
    asked = str(asked or '').strip()
    if asked and kept and asked != kept:
        raise SystemExit(f'The run "{name}" was started as {name_of(kept, root)}. It cannot be carried on as {name_of(asked, root)}. Use another --name for the other brand.')
    brand = asked or kept or active_id(root)
    if not brand:
        return ''
    marker = root / 'out' / '.rendering.json'
    other = _json(marker)
    if other.get('brand') and other['brand'] != brand and other.get('pid') != os.getpid() and _alive(other.get('pid')):
        raise SystemExit(f'Another run is being made as {name_of(other["brand"], root)} right now. Two brands cannot be made at once: wait for it to finish, then start this one.')
    try:
        switch(brand, root)
    except ValueError as e:
        raise SystemExit(str(e))
    work.mkdir(parents=True, exist_ok=True)
    if kept != brand:
        _write(work / 'brand.json', json.dumps({'id': brand, 'name': name_of(brand, root)}, indent=2) + '\n')
    try:
        _write(marker, json.dumps({'pid': os.getpid(), 'brand': brand, 'run': name}) + '\n')
    except OSError:
        pass
    import atexit
    atexit.register(_finish_run, work.parent, brand, marker)
    try:  # results are kept per brand, so this run reads and adds to its own brand's results
        import learn
        mine = brand != owner(root)  # the owner's results are the plain learn/ folder, so nothing needs to be said for it
        learn.use_brand(brand if mine else None, root if mine else None)
    except Exception:
        pass
    return brand


def stamp_run(run, brand):
    """Write the brand into the run's own files (work/choices.json and schedule.made_with), where they exist and do not say yet."""
    run = Path(run)
    choices = _json(run / 'work' / 'choices.json')
    if choices and choices.get('brand') != brand:
        _write(run / 'work' / 'choices.json', json.dumps({**choices, 'brand': brand}, indent=2, ensure_ascii=False))
    schedule = _json(run / 'schedule.json')
    if schedule and isinstance(schedule.get('made_with', {}), dict) and not (schedule.get('made_with') or {}).get('brand'):
        schedule['made_with'] = {**(schedule.get('made_with') or {}), 'brand': brand}
        _write(run / 'schedule.json', json.dumps(schedule, indent=2, ensure_ascii=False))


def _finish_run(run, brand, marker):
    try:
        stamp_run(run, brand)
        if _json(marker).get('pid') == os.getpid():
            Path(marker).unlink(missing_ok=True)
    except Exception:
        pass


# ---- where each brand's posts go

def accounts(brand=None, file=None, root=ROOT):
    """{platform: account id} for one brand, from social.accounts.json.

    The file is either the old flat shape {platform: id}, which belongs to owner(), or {brand: {platform: id}}."""
    root = Path(root)
    saved = _json(file or root / 'social.accounts.json')
    brand = brand or active_id(root)
    if saved and all(isinstance(v, dict) for v in saved.values()):
        mine = saved.get(brand) or {}
    else:
        mine = saved if brand == owner(root) else {}
    return {k: v for k, v in mine.items() if isinstance(k, str) and isinstance(v, str)}


def save_accounts(picks, brand=None, file=None, root=ROOT):
    """Save one brand's accounts and leave every other brand's as they are. A computer with one brand keeps the flat file."""
    root = Path(root)
    file = Path(file or root / 'social.accounts.json')
    saved = _json(file)
    brand = brand or active_id(root)
    nested = bool(saved) and all(isinstance(v, dict) for v in saved.values())
    if not nested and brand == owner(root):
        out = dict(picks)
    else:
        out = dict(saved) if nested else ({owner(root): saved} if saved and owner(root) else {})
        out[brand] = dict(picks)
    _write(file, json.dumps(out, indent=2))
    return out


def send_check(brand, found, picked, root=ROOT, environ=None):
    """Stop a send that would go out through the wrong brand. found is connection.load() for this brand.

    Raises SystemExit, naming the brand, when the brand has no connection, no accounts, or the connection in use belongs to another brand."""
    environ = os.environ if environ is None else environ
    label = name_of(brand, root)
    missing = [k for k in ('token', 'location', 'user') if not found.get(k)]
    if missing:
        raise SystemExit(f'{label} is not connected to a social planner yet (missing: {", ".join(missing)}). Nothing was sent. Open the app, choose {label} under "Where posts go", and connect it.')
    used = str(found.get('brand') or '')
    handed = str(environ.get('LVVE_CONNECTION_BRAND') or '').strip()  # set by the app when it hands a saved connection to this tool
    if (used and used != brand) or (handed and handed != brand):
        raise SystemExit(f'This run was made for {label}, but the connection in use belongs to {name_of(used if used and used != brand else handed, root)}. Nothing was sent.')
    if not picked:
        raise SystemExit(f'No accounts are chosen for {label}. Nothing was sent. Open the app, choose {label} under "Where posts go", and pick its accounts.')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--name'); p.add_argument('--accent'); p.add_argument('--background', default='#111827'); p.add_argument('--foreground', default='#ffffff'); p.add_argument('--muted')
    p.add_argument('--font', default='Inter'); p.add_argument('--cta', default=''); p.add_argument('--logo', help='Path under public/, such as brand/acme.webp'); p.add_argument('--url', default=''); p.add_argument('--from', dest='source')
    p.add_argument('--activate', action='store_true'); p.add_argument('--check', action='store_true')
    p.add_argument('--list', action='store_true', help='List the saved brands'); p.add_argument('--use', metavar='BRAND', help='Make a saved brand the active one')
    a = p.parse_args(argv)
    if a.list:
        for b in brands():
            print(f'{"*" if b["active"] else " "} {b["id"]:<28} {b["name"]}')
        return
    if a.use:
        try:
            print(f'Active brand is now {switch(a.use)["name"]}. Render a preview to confirm.')
        except ValueError as e:
            raise SystemExit(str(e))
        return
    if a.check:
        active, hits = leftovers()
        print(f'Active brand: {active}')
        print('Hard-coded brand names in src:\n' + '\n'.join(hits) if hits else 'No hard-coded brand names in src.')
        raise SystemExit(1 if hits else 0)
    try:
        if a.source:
            profile = json.loads(Path(a.source).read_text())
            profile = {**build(profile['name'], profile['colors']['accent'], profile['colors']['background'], profile['colors']['foreground'], profile['colors'].get('muted'),
                               profile.get('fonts', {}).get('heading', 'Inter'), profile.get('fonts', {}).get('mono', 'JetBrains Mono'), profile.get('cta', ''), profile.get('logo'), profile.get('url', '')), 'id': profile.get('id') or None}
            profile['id'] = profile['id'] or re.sub(r'[^a-z0-9]+', '-', profile['name'].lower()).strip('-')
        else:
            if not a.name or not a.accent:
                p.error('--name and --accent are required (or use --from)')
            profile = build(a.name, a.accent, a.background, a.foreground, a.muted, a.font, cta=a.cta, logo=a.logo, url=a.url)
            dest = ROOT / 'profiles' / f'{profile["id"]}.json'
            if dest.exists():
                raise SystemExit(f'{dest} exists; edit it or use --from')
            dest.write_text(json.dumps(profile, indent=2) + '\n')
            print(f'Profile written: {dest.relative_to(ROOT)}')
    except ValueError as e:
        raise SystemExit(str(e))
    if a.activate:
        if profile['id'] != active_id():
            leave()
        activate(profile)
        print(f'Active brand is now {profile["name"]}. Render a preview to confirm.')


if __name__ == '__main__':
    main()
