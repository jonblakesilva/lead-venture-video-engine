"""White-label setup: create a brand profile and make it the active brand.

The engine reads one file, brand.config.json, for its name, colors and fonts. This script writes a
profile under profiles/ and, with --activate, copies it to brand.config.json so every scene and
composition renders in that brand. It checks color contrast first and lists any leftover
references to the previous brand in the source.

Usage:
  python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" [--background "#0b1020"] [--foreground "#ffffff"] [--activate]
  python scripts/white_label.py --from profiles/acme-roofing.json --activate
  python scripts/white_label.py --check
"""
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r'#[0-9a-fA-F]{6}')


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


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--name'); p.add_argument('--accent'); p.add_argument('--background', default='#111827'); p.add_argument('--foreground', default='#ffffff'); p.add_argument('--muted')
    p.add_argument('--font', default='Inter'); p.add_argument('--cta', default=''); p.add_argument('--logo', help='Path under public/, such as brand/acme.webp'); p.add_argument('--url', default=''); p.add_argument('--from', dest='source')
    p.add_argument('--activate', action='store_true'); p.add_argument('--check', action='store_true')
    a = p.parse_args(argv)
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
        activate(profile)
        print(f'Active brand is now {profile["name"]}. Render a preview to confirm.')


if __name__ == '__main__':
    main()
