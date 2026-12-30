"""Turn one recording into quote cards and a carousel, using the speaker's exact words.

Picks strong standalone sentences for quote cards, takes the best short section for the carousel, and
grabs sharp frames with the speaker's face and eyes visible. Then it renders PNGs with your logo in one
of eleven looks: bold, notes, tweet, photo, clean, frame, poster, editorial, chat, checklist or spotlight
(--template all renders every look so you can choose).
The last carousel page is your call to action, set as cta_slide in brand.config.json.
The picks come from wording, not predicted results. Edit plan.json and run
again with --check to change them ("photo": "auto" grabs a new frame). Every line must still be in the transcript. Nothing is published.

Usage:
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --speaker "Your name"
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --section 74.8 95.8
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --check
  python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --check --stories   (quote cards also as 9:16 stories)
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

from clip_candidates import DEPENDENT, candidates
from hooks import score
from multiply_content import norm, sentences

LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight']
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
    """Words to color: a number if there is one, otherwise the end of the line, where the point usually lands."""
    m = NUMBER.search(text)
    if m:
        return m.group(0).rstrip(',')
    words = text.rstrip('.!?').split()
    if len(words) < 5:
        return ''
    tail = words[-1:] if len(words[-1]) >= 8 else words[-3:]
    return ' '.join(tail)


def stat(text):
    """A money or percent figure worth showing large. It must be in the text."""
    m = re.search(r'\$\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?%', text)
    return m.group(0).rstrip(',') if m else ''


def frame_pool(video, words, keep=10, report=None):
    """The most flattering frames in a recording, best first.

    People look their best between words: mouth closed, eyes open. So frames are taken from pauses, then
    ranked by a closed mouth, open eyes, a level head and sharpness. Frames that are unlike the speaker's usual look
    (eyes shut, looking down, leaning out of place) or have a hand up near the face lose points, and weak frames are dropped.
    Each entry is (score, time, frame, face box).
    """
    import cv2
    if not hasattr(cv2, 'CascadeClassifier'):
        raise SystemExit('Frame picking needs OpenCV 4: pip install -r requirements-media.txt')
    faces = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    eyes = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')
    smile = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_smile.xml')
    times = [(a['end'] + b['start']) / 2 for a, b in zip(words, words[1:]) if 0.16 <= b['start'] - a['end'] < 0.3]
    # A longer pause is where the mouth has time to close, so step through it.
    for a, b in zip(words, words[1:]):
        if b['start'] - a['end'] >= 0.3:
            times += [a['end'] + 0.1 + 0.12 * k for k in range(int((b['start'] - a['end'] - 0.15) / 0.12) + 1)]
    times += [w['end'] + 0.12 for w in words if w['text'].rstrip().endswith(('.', '!', '?'))]
    times = sorted(set(round(t, 2) for t in times))
    # Closed-mouth frames are rare (about 1 pause in 10 on a real talk), so look at many.
    if len(times) > 450:
        times = times[::len(times) // 450 + 1]
    import numpy as np
    cap, notes = cv2.VideoCapture(str(video)), []
    fps, at = cap.get(cv2.CAP_PROP_FPS) or 30.0, [0]

    def grab(t):
        # Stepping forward is far quicker than jumping when the next frame is close.
        k = int(round(t * fps))
        if at[0] <= k <= at[0] + 240:
            for _ in range(k - at[0]):
                cap.grab()
        else:
            cap.set(cv2.CAP_PROP_POS_FRAMES, k)
        ok, img = cap.read()
        at[0] = k + 1
        return img if ok else None

    for t in times:
        img = grab(t)
        if img is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        boxes = faces.detectMultiScale(gray, 1.1, 6, minSize=(gray.shape[0] // 8,) * 2)
        if not len(boxes):
            continue
        x, y, w, h = (int(v) for v in max(boxes, key=lambda f: f[2] * f[3]))
        face = gray[y:y + h, x:x + w]
        pair = eyes.detectMultiScale(face[h // 5:h * 3 // 5], 1.1, 6, minSize=(w // 9, w // 9))
        open_eyes = min(2, len(pair))
        level = 1.0
        if len(pair) >= 2:
            (ax, ay, aw, ah), (bx, by, bw, bh) = sorted(pair, key=lambda e: -e[2])[:2]
            level = 1.0 if abs((ay + ah / 2) - (by + bh / 2)) < h * 0.06 else 0.7
        mouth = face[h * 3 // 5:, w // 5:w * 4 // 5]
        smiling = len(smile.detectMultiScale(mouth, 1.6, 22, minSize=(w // 4, w // 8))) > 0
        sharp = min(1.0, cv2.Laplacian(face, cv2.CV_64F).var() / 120)
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype('int16')
        tone = np.median(lab[y + h // 3:y + h * 2 // 3, x + w // 3:x + w * 2 // 3].reshape(-1, 3), axis=0)
        # An open mouth shows teeth (much brighter and less red than the skin) or a dark gap (far darker than the skin).
        # Both are measured against this person's own skin, so a dim room or a dark beard does not fool it.
        lips = lab[y + int(h * .62):y + int(h * .92), x + int(w * .28):x + int(w * .72)]
        teeth = float(((lips[:, :, 0] > tone[0] + 25) & (lips[:, :, 1] < tone[1] - 6)).mean()) if lips.size else 0.0
        gap = float((lips[:, :, 0] < tone[0] * 0.35).mean()) if lips.size else 0.0
        mouth_open = min(1.0, teeth / 0.004 + max(0.0, gap - 0.01) / 0.012)
        # Where skin color is in the whole picture, kept small. Compared later with where it usually is, to find a raised hand.
        small = cv2.resize(lab.astype('float32'), (96, 54), interpolation=cv2.INTER_AREA)
        # Color matters more than brightness here: a hand held nearer the light is brighter than the face.
        skin = (np.abs(small[:, :, 1:] - tone[1:]).sum(axis=2) < 16) & (small[:, :, 0] > tone[0] * 0.6)
        # The eyes and brows as a small picture, to compare with how this person usually looks.
        look = cv2.resize(face[h // 5:h * 11 // 20, w // 10:w * 9 // 10], (64, 28), interpolation=cv2.INTER_AREA).astype('float32')
        look = (look - look.mean()) / (look.std() + 1e-6)
        # Mid-word is the least flattering thing a frame can be, so it costs more than anything else.
        # The smile bonus is only for a closed mouth: the smile detector also fires on teeth shown mid-word.
        score = (0.25 + 0.3 * open_eyes) * level * (1.25 if smiling and mouth_open < 0.3 else 1) * (0.6 + 0.4 * sharp) * (1 - 0.85 * mouth_open)
        notes.append({'t': t, 'face': (x, y, w, h), 'size': gray.shape, 'base': float(score), 'eyes': open_eyes, 'level': level, 'smile': smiling, 'sharp': round(float(sharp), 2),
                      'teeth': round(teeth, 4), 'gap': round(gap, 4), 'open': round(mouth_open, 2), 'skin': skin, 'look': look})
    if notes:
        # What is usual in this recording: where skin-colored things sit (a warm wall, the neck), how the eyes look, where the head is.
        usual = np.mean([n['skin'] for n in notes], axis=0)
        typical = np.median([n['look'] for n in notes], axis=0)
        cx, cy, cw = np.median([(n['face'][0] + n['face'][2] / 2, n['face'][1] + n['face'][3] / 2, n['face'][2]) for n in notes], axis=0)
        for n in notes:
            (x, y, w, h), (H, W) = n['face'], n['size']
            # A hand: skin color beside or below the face, in a place that is not usually skin-colored. The face and neck are left out.
            sx, sy = 96 / W, 54 / H
            new = cv2.morphologyEx((n['skin'] & (usual < 0.2)).astype('uint8'), cv2.MORPH_OPEN, np.ones((2, 2), 'uint8')) > 0
            near = np.zeros_like(new)
            near[max(0, int((y + h * .3) * sy)):int((y + h * 2.3) * sy) + 1, max(0, int((x - w * 1.5) * sx)):int((x + w * 2.5) * sx) + 1] = True
            near[max(0, int((y - h * .3) * sy)):int((y + h * 1.3) * sy) + 1, max(0, int((x - w * .25) * sx)):int((x + w * 1.25) * sx) + 1] = False
            # Counted in faces: an open hand is about half a face.
            n['hand'] = round(float(new[near].sum() / max(1.0, w * sx * h * sy)), 3)
            n['match'] = float((n['look'] * typical).mean())
            n['moved'] = round(float(np.hypot(x + w / 2 - cx, y + h / 2 - cy) / cw), 3)
        normal_hand = float(np.median([n['hand'] for n in notes]))
        normal_look = float(np.median([n['match'] for n in notes]))
        for n in notes:
            # Eyes closed or looking down make the eye area unlike the usual one. Leaning far out of the usual spot is a gesture, not a pose.
            away = min(1.0, max(0.0, (normal_look - n['match'] - 0.04) / 0.12))
            lean = min(1.0, max(0.0, (n['moved'] - 0.1) / 0.12))
            hand = min(1.0, max(0.0, (n['hand'] - normal_hand - 0.04) / 0.1))
            n['score'] = round(n['base'] * (1 - 0.6 * away) * (1 - 0.4 * lean) * (1 - 0.6 * hand), 4)
            n['match'] = round(n['match'], 3)
    if report is not None:
        report.extend({k: v for k, v in n.items() if k not in ('skin', 'look')} for n in notes)
    best = []
    for n in sorted(notes, key=lambda n: -n['score']):
        # A weak frame is never worth it: cards share a good photo before they show a bad one.
        if best and n['score'] < best[0]['score'] * 0.55:
            break
        if all(abs(n['t'] - g['t']) > 1.5 for g in best):
            best.append(n)
        if len(best) == keep:
            break
    # Only the chosen frames are read again and kept, so a long recording does not fill the memory.
    got = {n['t']: grab(n['t']) for n in sorted(best, key=lambda n: n['t'])}
    cap.release()
    return [[n['score'], n['t'], got[n['t']], n['face']] for n in best if got[n['t']] is not None]


def save_shots(frame, face, folder, name, cutout=False):
    """Write a 4:5 photo and a square face crop. With cutout, also the speaker with the background removed."""
    import cv2
    x, y, w, h = face
    H, W = frame.shape[:2]
    folder.mkdir(parents=True, exist_ok=True)
    # Start just above the hair so the face sits in the top half and text has room underneath.
    top = max(0, min(int(y - h * .75), H - int(h * 2.6)))
    pw = min(W, (H - top) * 4 // 5); left = max(0, min(W - pw, x + w // 2 - pw // 2))
    cv2.imwrite(str(folder / f'{name}.jpg'), frame[top:, left:left + pw], [cv2.IMWRITE_JPEG_QUALITY, 93])
    side = min(H, W, int(h * 1.6)); ax = max(0, min(W - side, x + w // 2 - side // 2)); ay = max(0, min(H - side, y + h // 2 - int(side * .52)))
    cv2.imwrite(str(folder / f'{name}-face.jpg'), frame[ay:ay + side, ax:ax + side], [cv2.IMWRITE_JPEG_QUALITY, 93])
    # A wide 3:2 crop with the whole head and some air above it, for looks that put the photo in a landscape box.
    ch = min(H, int(h * 2.0), W * 2 // 3); cw = ch * 3 // 2
    wy = max(0, min(H - ch, int(y - h * .35 - ch * .1))); wx = max(0, min(W - cw, x + w // 2 - cw // 2))
    cv2.imwrite(str(folder / f'{name}-wide.jpg'), frame[wy:wy + ch, wx:wx + cw], [cv2.IMWRITE_JPEG_QUALITY, 93])
    out = {'photo': f'{name}.jpg', 'wide': f'{name}-wide.jpg', 'avatar': f'{name}-face.jpg', 'faceY': round((y + h / 2 - top) / (H - top), 3), 'faceH': round(h / (H - top), 3)}
    if cutout:
        try:
            from rembg import new_session, remove
            from PIL import Image
        except ImportError:
            print('Background removal is not installed, so the cover uses a framed photo. For a cutout: pip install -r requirements-media.txt')
            return out
        person = remove(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), session=new_session('u2net'))
        box = person.getchannel('A').point(lambda a: 255 if a > 40 else 0).getbbox()
        if box and (box[2] - box[0]) * (box[3] - box[1]) > W * H * .08:
            # Keep head and shoulders. Anything further out is furniture the model kept.
            person.crop((max(box[0], int(x + w / 2 - w * 1.35)), box[1], min(box[2], int(x + w / 2 + w * 1.35)), H)).save(folder / f'{name}-cutout.png')
            out['cutout'] = f'{name}-cutout.png'
    return out


class Shots:
    """Hands out the best frames one at a time, so cards do not all share one photo."""
    def __init__(self, video, words, folder, public):
        self.pool, self.folder, self.public, self.used = frame_pool(video, words), folder, public, 0

    def next(self, name, cutout=False):
        if not self.pool:
            return {}
        # The cover gets the single best frame. The rest take turns.
        _, _, frame, face = self.pool[0] if cutout else self.pool[self.used % len(self.pool)]
        self.used += 0 if cutout else 1
        return {k: v if isinstance(v, float) else (self.folder / v).relative_to(self.public).as_posix() for k, v in save_shots(frame, face, self.folder, name, cutout).items()}


def shot_folder(public, out):
    """Photos go under public/ so the renderer can read them. Named after the output so runs never mix."""
    out = Path(out).resolve()
    return public / 'pack' / f'{out.parent.name}-{out.name}'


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
    p.add_argument('--template', choices=LOOKS + ['all'], help='Look of the cards. all renders every look so you can choose.')
    p.add_argument('--size', choices=['portrait', 'square', 'story'], default='portrait')
    p.add_argument('--stories', action='store_true', help='Also save every quote card as a 1080x1920 story (LOOK/story-NN.png and .jpg) for Instagram and Facebook Stories')
    p.add_argument('--plan-only', action='store_true', help='Write plan.json and the photos, but do not render yet')
    p.add_argument('--check', action='store_true', help='Check an edited plan against the transcript and render it again')
    a = p.parse_args(argv)
    words = json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words']
    out, video = Path(a.output), Path(a.video).resolve()
    file = out / 'plan.json'
    if a.check:
        plan = json.loads(file.read_text(encoding='utf-8'))
        # "photo": "auto" grabs a frame from the moment the line is said.
        public, sents, picker = Path('public').resolve(), sentences(words), None
        for i, c in enumerate(plan['quotes'] + plan['carousel'], 1):
            if c.get('photo') == 'auto':
                picker = picker or Shots(video, words, shot_folder(public, out), public)
                got = picker.next(f'picked-{i:02d}', cutout=c.get('role') == 'cover')
                if not got:
                    raise SystemExit(f'No clear face found for "{c["text"][:50]}". Remove "photo" or choose another line.')
                c.update({k: v for k, v in got.items() if k != 'avatar'})
                if c.get('role') == 'cover' and got.get('avatar'):
                    plan['avatar'] = got['avatar']  # the small face on tweet and notes cards follows the new cover frame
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
        folder = shot_folder(public, out)
        quotes, picker = [], Shots(video, words, folder, public)
        for i, q in enumerate(pick_quotes(sents, a.quotes), 1):
            got = picker.next(f'quote-{i:02d}')
            quotes.append({'role': 'quote', 'text': q['text'], 'highlight': mark(q['text']), 'start': q['start'], **{k: v for k, v in got.items() if k != 'avatar'}})
        carousel, avatar = [], ''
        for i, s in enumerate(pages(sents, start, end)):
            got = picker.next(f'slide-{i + 1:02d}', cutout=i == 0)
            avatar = avatar or got.pop('avatar', '')
            got.pop('avatar', None)
            number = stat(s['text']) if i else ''
            carousel.append({'role': 'cover' if i == 0 else 'stat' if number else 'point', 'text': s['text'], 'highlight': mark(s['text']), **({'stat': number} if number else {}), 'start': s['start'], **got})
        plan = {'review_required': True, 'template': a.template or 'bold', 'speaker': a.speaker, 'handle': config.get('handle', ''), 'footer': config.get('url', ''), 'avatar': avatar,
                'cta': config.get('cta_slide', ''), 'size': a.size, 'quotes': quotes, 'carousel': carousel}
        out.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    bad = problems(plan, words)
    if bad:
        raise SystemExit('\n'.join(bad))
    if a.plan_only:
        print(f'Plan saved: {file}. Edit it, then run again with --check.')
        return
    sys.stdout.flush()
    subprocess.run(['node', str(Path(__file__).with_name('cards.mjs')), str(file)] + (['--template', a.template] if a.template else []) + (['--stories'] if a.stories else []), check=True)


if __name__ == '__main__':
    main()
