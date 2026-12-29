"""Visual design QA for rendered images and brand colors.

Checks what a machine can check: brand color contrast (WCAG), image size against platform presets,
blank or flat frames, content crowding the edges, and content sitting where vertical platforms
draw their own buttons and captions. It cannot judge taste, so every report says a person still
needs to look.

Usage: python scripts/design_qa.py out/cards [more files or folders] [--brand brand.config.json] [--report out/design-qa.json] [--strict]
"""
import argparse, json
from pathlib import Path

SIZES = {(1080, 1920): 'vertical', (1080, 1350): 'portrait', (1080, 1080): 'square', (1920, 1080): 'landscape', (3840, 2160): 'landscape 4K', (1280, 720): 'thumbnail'}
# Fractions of the frame that vertical feeds cover with their own interface.
VERTICAL_UNSAFE = {'top': 0.08, 'bottom': 0.16}


def luminance(hex_color):
    h = hex_color.lstrip('#')
    out = []
    for i in (0, 2, 4):
        s = int(h[i:i + 2], 16) / 255
        out.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_brand(colors):
    issues = []
    pairs = [('foreground', 'background', 4.5, 'body text'), ('accent', 'background', 3.0, 'accent text and shapes'), ('muted', 'background', 3.0, 'secondary text')]
    for a, b, need, use in pairs:
        if a in colors and b in colors:
            ratio = contrast(colors[a], colors[b])
            if ratio < need:
                issues.append({'level': 'fail', 'check': 'contrast', 'detail': f'{a} on {b} is {ratio:.2f}:1; {use} needs {need}:1'})
    return issues


def ink_share(gray, box, background, threshold=28):
    region = gray.crop(box)
    hist = region.histogram()
    total = sum(hist) or 1
    return sum(n for value, n in enumerate(hist) if abs(value - background) > threshold) / total


def median_level(region):
    hist, seen = region.histogram(), 0
    half = sum(hist) / 2
    for value, n in enumerate(hist):
        seen += n
        if seen >= half:
            return value
    return 0


def check_image(path):
    from PIL import Image, ImageStat
    issues = []
    with Image.open(path) as im:
        w, h = im.size
        gray = im.convert('L').resize((max(1, w // 4), max(1, h // 4)))
    gw, gh = gray.size
    kind = SIZES.get((w, h))
    if not kind:
        issues.append({'level': 'warn', 'check': 'size', 'detail': f'{w}x{h} is not a platform preset'})
    hist = gray.histogram()
    spread = ImageStat.Stat(gray).stddev[0]
    if spread < 4:
        issues.append({'level': 'fail', 'check': 'blank', 'detail': 'frame is blank or nearly one flat color'})
        return {'file': str(path), 'size': [w, h], 'kind': kind, 'issues': issues}
    cum, total, lo, hi = 0, sum(hist), 0, 255
    for value, n in enumerate(hist):
        cum += n
        if cum >= total * 0.02 and lo == 0:
            lo = value
        if cum >= total * 0.98:
            hi = value
            break
    if hi - lo < 60:
        issues.append({'level': 'warn', 'check': 'low-contrast', 'detail': f'tonal range is only {hi - lo} of 255; text may be hard to read'})
    background = max(range(256), key=lambda v: hist[v])
    edge = max(2, int(min(gw, gh) * 0.025))
    borders = {'left': (0, 0, edge, gh), 'right': (gw - edge, 0, gw, gh), 'top': (0, 0, gw, edge), 'bottom': (0, gh - edge, gw, gh)}
    busy = [name for name, box in borders.items() if ink_share(gray, box, median_level(gray.crop(box))) > 0.35]
    if busy and ink_share(gray, (0, 0, gw, gh), background) < 0.6:
        issues.append({'level': 'warn', 'check': 'edge-crowding', 'detail': 'content touches the ' + ', '.join(busy) + ' edge; check margins'})
    if kind == 'vertical':
        for name, frac in VERTICAL_UNSAFE.items():
            box = (0, 0, gw, int(gh * frac)) if name == 'top' else (0, int(gh * (1 - frac)), gw, gh)
            # Fine detail (text, icons) is what matters here, so measure local contrast, not fill.
            region = gray.crop(box)
            fine = ImageStat.Stat(region.filter(_edges())).mean[0]
            if fine > 9:
                issues.append({'level': 'warn', 'check': 'safe-zone', 'detail': f'detail in the {name} {int(frac * 100)}% of a vertical frame, where platform controls sit'})
    return {'file': str(path), 'size': [w, h], 'kind': kind, 'issues': issues}


def _edges():
    from PIL import ImageFilter
    return ImageFilter.FIND_EDGES


def collect(paths):
    files = []
    for p in map(Path, paths):
        files += sorted(x for x in p.rglob('*') if x.suffix.lower() in ('.png', '.jpg', '.jpeg')) if p.is_dir() else [p]
    return files


def run(paths, brand_path=None):
    report = {'brand': [], 'images': [], 'human_visual_review_required': True}
    if brand_path:
        report['brand'] = check_brand(json.loads(Path(brand_path).read_text()).get('colors', {}))
    report['images'] = [check_image(f) for f in collect(paths)]
    levels = [i['level'] for i in report['brand']] + [i['level'] for im in report['images'] for i in im['issues']]
    report['summary'] = {'images': len(report['images']), 'fail': levels.count('fail'), 'warn': levels.count('warn')}
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('paths', nargs='*'); p.add_argument('--brand'); p.add_argument('--report'); p.add_argument('--strict', action='store_true', help='Exit 1 on warnings too')
    a = p.parse_args(argv)
    report = run(a.paths, a.brand)
    text = json.dumps(report, indent=2)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(text)
    print(text if not a.report else json.dumps(report['summary']))
    s = report['summary']
    raise SystemExit(1 if s['fail'] or (a.strict and s['warn']) else 0)


if __name__ == '__main__':
    main()
