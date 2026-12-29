"""Turn one recording into quote cards and a carousel, using the speaker's exact words.

Picks strong standalone sentences for quote cards, takes the best short section for the carousel, and
grabs sharp frames with the speaker's face and eyes visible. Then it renders PNGs with your logo.
The picks come from wording, not predicted results. Edit plan.json and run
again with --check to change them ("photo": "auto" grabs a new frame). Every line must still be in the transcript. Nothing is published.

Usage:
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --speaker "Your name"
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --section 74.8 95.8
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --check
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

from clip_candidates import DEPENDENT, candidates
from hooks import score
from multiply_content import norm, sentences

NUMBER = re.compile(r'\$?\d[\d,]*(?:\.\d+)?%?(?: (?:days|hours|months|years|reviews|leads))?')


def first(text):
    return re.sub(r"[^a-z']", '', text.split()[0].lower())


def pick_quotes(sents, count=4):
    pool = []
    for i, s in enumerate(sents):
        n = len(s['text'].split())
        if 6 <= n <= 20 and first(s['text']) not in DEPENDENT and s['text'].rstrip().endswith(('.', '!')):
            pool.append((score(s['text'])['score'], i, s))
    chosen = []
    for _, i, s in sorted(pool, key=lambda x: (-x[0], x[1])):
        if all(abs(i - j) > 2 for j, _ in chosen):
            chosen.append((i, s))
        if len(chosen) == count:
            break
    return [s for _, s in sorted(chosen, key=lambda x: x[0])]


def pages(sents, start, end, most=8, longest=24):
    """One thought per page. Short neighbours share a page; the first line always stands alone."""
    inside = [s for s in sents if s['start'] >= start - .05 and s['end'] <= end + .05]
    out = []
    for s in inside:
        if len(out) > 1 and len((out[-1]['text'] + ' ' + s['text']).split()) <= 12:
            out[-1] = {**out[-1], 'text': out[-1]['text'] + ' ' + s['text'], 'end': s['end']}
        else:
            out.append(dict(s))
    if not 3 <= len(out) <= most:
        raise SystemExit(f'That section makes {len(out)} pages. Choose one that makes 3 to {most} with --section START END.')
    return [p for p in out if len(p['text'].split()) <= longest + 10]


def mark(text):
    m = NUMBER.search(text)
    return m.group(0) if m else ''


def face_frame(video, start, end, target):
    """Save the sharpest frame in the range that shows a face with open eyes. Returns the face position."""
    import cv2
    if not hasattr(cv2, 'CascadeClassifier'):
        raise SystemExit('Frame picking needs OpenCV 4: pip install -r requirements-media.txt')
    faces = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    eyes = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye_tree_eyeglasses.xml')
    cap, best = cv2.VideoCapture(str(video)), None
    steps = 14
    for k in range(steps):
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + (end - start) * (k + .5) / steps) * 1000)
        ok, img = cap.read()
        if not ok:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape
        found = faces.detectMultiScale(gray, 1.1, 6, minSize=(h // 8, h // 8))
        if not len(found):
            continue
        x, y, fw, fh = max(found, key=lambda f: f[2] * f[3])
        crop = gray[y:y + fh, x:x + fw]
        quality = cv2.Laplacian(crop, cv2.CV_64F).var() * (1 + min(2, len(eyes.detectMultiScale(crop[:fh * 2 // 3], 1.05, 4))))
        if best is None or quality > best[0]:
            best = (quality, img, (x + fw / 2) / w, (y + fh / 2) / h, fh / h)
    if best is None:
        return None
    _, img, cx, cy, size = best
    # Crop around the head and shoulders so the person fills the card.
    h, w = img.shape[:2]
    ch = min(h, int(h * size * 2.5)); cw = min(w, int(ch * 1.38))
    left = max(0, min(w - cw, int(cx * w - cw / 2))); top = max(0, min(h - ch, int(cy * h - ch * .46)))
    target.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(target), img[top:top + ch, left:left + cw], [cv2.IMWRITE_JPEG_QUALITY, 94])
    return {'x': 50, 'y': 40}


def problems(plan, words):
    """Everything on a card must be something the speaker said."""
    said = norm(' '.join(w['text'] for w in words))
    out = []
    for name in ('quotes', 'carousel'):
        for i, c in enumerate(plan[name], 1):
            for part in filter(None, [c.get('quote') or c['text'], c.get('stat')]):
                if norm(part).rstrip('.') not in said:
                    out.append(f'{name} {i}: not in the transcript: "{part[:70]}"')
            if c.get('highlight') and c['highlight'] not in c['text']:
                out.append(f'{name} {i}: highlight is not in the text')
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video'); p.add_argument('transcript'); p.add_argument('output')
    p.add_argument('--speaker', default=''); p.add_argument('--quotes', type=int, default=4)
    p.add_argument('--section', nargs=2, type=float, metavar=('START', 'END'), help='Part of the video to use for the carousel')
    p.add_argument('--size', choices=['portrait', 'square', 'story'], default='portrait')
    p.add_argument('--check', action='store_true', help='Check an edited plan against the transcript and render it again')
    a = p.parse_args(argv)
    words = json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words']
    out, video = Path(a.output), Path(a.video).resolve()
    file = out / 'plan.json'
    if a.check:
        plan = json.loads(file.read_text(encoding='utf-8'))
        # "photo": "auto" grabs a frame from the moment the line is said.
        public, sents = Path('public').resolve(), sentences(words)
        for i, c in enumerate(plan['quotes'] + plan['carousel'], 1):
            if c.get('photo') == 'auto':
                s = next((s for s in sents if norm(c['text']).rstrip('.') in norm(s['text'])), None)
                shot = public / 'pack' / out.name / f'picked-{i:02d}.jpg'
                focus = s and face_frame(video, max(0, s['start'] - 1), s['end'] + 1, shot)
                if not focus:
                    raise SystemExit(f'No clear face found for "{c["text"][:50]}". Remove "photo" or choose another line.')
                c.update(photo=shot.relative_to(public).as_posix(), focus=focus)
        file.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    else:
        if file.exists():
            raise SystemExit(f'{file} exists. Use --check to render your edited plan, or choose a new folder.')
        public = Path('public').resolve()
        sents = sentences(words)
        if a.section:
            start, end = a.section
        else:
            best = next((c for c in candidates(words, 12, 40) if 3 <= len(sentences([w for w in words if c['start'] <= w['start'] and w['end'] <= c['end']])) <= 8), None)
            if not best:
                raise SystemExit('No clear section found for the carousel. Choose one with --section START END.')
            start, end = best['start'], best['end']
        config = json.loads((Path(__file__).resolve().parents[1] / 'brand.config.json').read_text(encoding='utf-8'))
        folder = public / 'pack' / out.name
        quotes = []
        for i, s in enumerate(pick_quotes(sents, a.quotes), 1):
            card = {'kind': 'quote', 'text': s['text'], 'highlight': mark(s['text']), 'start': s['start']}
            if i % 2:
                shot = folder / f'quote-{i:02d}.jpg'
                focus = face_frame(video, max(0, s['start'] - 1), s['end'] + 1, shot)
                if focus:
                    card.update(kind='photo', photo=shot.relative_to(public).as_posix(), focus=focus)
            quotes.append(card)
        carousel = [{'text': s['text'], 'highlight': mark(s['text']), 'start': s['start']} for s in pages(sents, start, end)]
        cover = folder / 'cover.jpg'
        focus = face_frame(video, start, end, cover)
        if focus:
            carousel[0].update(photo=cover.relative_to(public).as_posix(), focus=focus)
        plan = {'review_required': True, 'speaker': a.speaker, 'footer': config.get('url', ''), 'size': a.size, 'quotes': quotes, 'carousel': carousel}
        out.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    bad = problems(plan, words)
    if bad:
        raise SystemExit('\n'.join(bad))
    sys.stdout.flush()
    subprocess.run(['node', str(Path(__file__).with_name('cards.mjs')), str(file)], check=True)


if __name__ == '__main__':
    main()
