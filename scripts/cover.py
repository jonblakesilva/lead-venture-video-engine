"""A cover image for a short, so the grid and the thumbnail are not a random frame.

  python scripts/cover.py public/runs/talk/short-01.mp4 out/runs/talk/work/short-01.json out/runs/talk/shorts/short-01-cover.jpg \
      --hook "You get a 10-day, no questions refund." [--props out/runs/talk/work/short-01-props.json] [--start 0 --end 19.5]

The frame is chosen by the same rules as the photos on quote cards (content_pack.frame_pool: taken from a pause, eyes open,
mouth closed, level head, no hand near the face), but only from this short's own seconds, and it is cropped the way the
vertical short is. The hook goes on it word for word, at most 3 lines, above or below the face, inside the rows Instagram keeps
when it crops a cover to 4:5. When no frame is good enough, or the title cannot stay off the face, no cover is made:
the platform's own frame is better than an unflattering one. scripts/run.py calls make() after each short.
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'public'
sys.path.insert(0, str(Path(__file__).parent))
import content_pack, export_platforms  # noqa: E402

ENTRY = ROOT / 'src' / 'index.tsx'
# What a frame must show before it may be a cover. frame_pool only ranks frames, so its best can still be a blink or a word
# half said. These limits are in frame_pool's own measures and were set on a real talk (dim room, glasses, short beard).
MAX_TEETH = 0.002  # share of the mouth area that is teeth: none showing
MAX_GAP = 0.02     # share that is a dark gap. A closed mouth in a dim room still shades about 0.01 to 0.018
MIN_SHARP = 0.25
MAX_MOVED = 0.16   # face widths away from where the head usually is
EXTRA_HAND = 0.04  # faces' worth of skin color near the face, above what is usual in this short
LOOK_SLACK = 0.04  # how far the eye area may be from the usual look (eyes shut or looking down fall further)
TRIES = 14
# The head is taller than the face box a detector returns: hair above it, chin and beard under it.
HAIR, CHIN, GAP = 0.22, 0.08, 28


def numbers(file=ROOT / 'src' / 'Cover.tsx'):
    """COVER from src/Cover.tsx, so the title is placed here exactly as it is drawn."""
    return json.loads(re.search(r'^export const COVER = (\{.*\});$', Path(file).read_text(encoding='utf-8'), re.M).group(1))


COVER = numbers()
W, H = COVER['width'], COVER['height']


def crop_box(width, height, face, focus_x=None):
    """The part of a source frame the vertical short shows: (left, top, width, height) in source pixels.

    The short fills 9:16 and slides sideways to the tracked focus (cropPosition in src/scenes/speaker.tsx). focus_x is that
    focus as a percent of the source width. Without it the crop is centered on the face.
    """
    if width * H <= height * W:  # already 9:16 or taller: full width, cut top and bottom around the face
        ch = min(height, round(width * H / W))
        return 0, max(0, min(height - ch, round(face[1] + face[3] / 2 - ch * 0.42))), width, ch
    cw = round(height * W / H)
    center = width * focus_x / 100 if focus_x is not None else face[0] + face[2] / 2
    return max(0, min(width - cw, round(center - cw / 2))), 0, cw, height


def focus_at(t, keys):
    """Tracked focus x at a time, as the short reads it (focusAt in src/scenes/speaker.tsx). None without keyframes."""
    keys = sorted((k for k in keys or [] if 't' in k and 'x' in k), key=lambda k: k['t'])
    if not keys:
        return None
    if t <= keys[0]['t']:
        return keys[0]['x']
    for a, b in zip(keys, keys[1:]):
        if t <= b['t']:
            return a['x'] + (b['x'] - a['x']) * (t - a['t']) / max(1e-6, b['t'] - a['t'])
    return keys[-1]['x']


def fit(text, room):
    """Largest type that keeps the title at most 3 lines and no taller than room pixels: (size, lines), or None.

    Measured with the letter widths of src/hookFit.ts, as coverFit in src/Cover.tsx does.
    """
    wide = W * (1 - 2 * COVER['side'])
    for size in range(COVER['base'], COVER['min'] - 1, -COVER['step']):
        lines = export_platforms.hook_lines(text, wide / size)
        if lines <= COVER['maxLines'] and lines * size * COVER['lineHeight'] <= room:
            return size, lines
    return None


def layout(text, face):
    """Where the title and logo go on the cover for a face box (x, y, w, h) in cover pixels. None when the title cannot stay off the face.

    The title sits above the head when it fits there, otherwise below the chin, and hugs the head so a crop tighter than 4:5
    keeps most of it. The logo goes on the other side of the face, or next to the title when that side has no room. Everything
    stays inside the rows that survive a 4:5 center crop (safeTop to safeBottom).
    """
    logo, gap = COVER['logo'], COVER['gap']
    head_top, head_bottom = face[1] - face[3] * HAIR, face[1] + face[3] * (1 + CHIN)
    over, under = (COVER['safeTop'] + COVER['pad'], head_top - GAP), (head_bottom + GAP, COVER['safeBottom'] - COVER['pad'])
    for place, (top, bottom), other in (('above', over, under), ('below', under, over)):
        apart = other[1] - other[0] >= logo
        if not apart:  # the logo shares the title's side, at the edge away from the face
            top, bottom = (top + logo + gap, bottom) if place == 'above' else (top, bottom - logo - gap)
        found = fit(text, bottom - top)
        if found:
            size, lines = found
            tall = lines * size * COVER['lineHeight']
            logo_top = (over[0] if (place == 'above') != apart else under[1] - logo)
            return {'place': place, 'top': round(top), 'bottom': round(bottom), 'size': size, 'lines': lines, 'logoTop': round(logo_top),
                    'block': [round(bottom - tall), round(bottom)] if place == 'above' else [round(top), round(top + tall)]}
    return None


def highlight(text):
    """One word of the hook to color: its number when it has one, otherwise its last word. Always a piece of the text."""
    marked = content_pack.mark(text)
    word = next((w.strip('.,!?;:"') for w in text.split() if marked and marked.split()[0] in w), '') if re.search(r'\d', marked) else (marked.split() or [''])[-1]
    return word if word and word in text else ''


def acceptable(note, usual):
    """Whether frame_pool found nothing wrong with a frame. note is the frame's entry in its report, usual the medians of the short."""
    return (note['eyes'] >= 1 and note['level'] >= 1 and note['teeth'] <= MAX_TEETH and note['gap'] <= MAX_GAP and note['sharp'] >= MIN_SHARP
            and note.get('moved', 0) <= MAX_MOVED and note.get('hand', 0) <= usual['hand'] + EXTRA_HAND and note.get('match', 1) >= usual['match'] - LOOK_SLACK)


def eyes_open(frame, face):
    """A second look at the eyes, with OpenCV's detector made for glasses. The plain one sometimes takes a glasses frame over a shut eye for an eye."""
    import cv2
    x, y, w, h = face
    band = cv2.cvtColor(frame[y + h // 5:y + h * 3 // 5, x:x + w], cv2.COLOR_BGR2GRAY)
    return len(cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye_tree_eyeglasses.xml').detectMultiScale(band, 1.05, 6, minSize=(w // 9, w // 9))) > 0


def read_frame(video, t):
    """The frame frame_pool looked at for a time."""
    import cv2
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * (cap.get(cv2.CAP_PROP_FPS) or 30.0))))
    ok, img = cap.read()
    cap.release()
    return img if ok else None


def choose(video, words, start, end, pool=None, check=eyes_open, read=read_frame):
    """The best acceptable frame between start and end: ((time, frame, face box), '') or (None, reason).

    frame_pool looks only at this short's own pauses and ranks them. Its frames are then taken best first, and the first
    one with nothing wrong is the cover. None is returned rather than a frame with shut eyes or an open mouth.
    """
    import statistics
    inside = [w for w in words if w['start'] >= start - 0.01 and w['end'] <= end + 0.01]
    if len(inside) < 2:
        return None, 'too few words in this short to find a pause'
    report = []
    got = {t: (frame, face) for _, t, frame, face in (pool or content_pack.frame_pool)(video, inside, keep=6, report=report)}
    report = [n for n in report if start <= n['t'] <= end]
    if not report:
        return None, 'no face was found'
    usual = {k: statistics.median(n.get(k, 0) for n in report) for k in ('hand', 'match')}
    for n in sorted(report, key=lambda n: -n['score'])[:TRIES]:
        if not acceptable(n, usual):
            continue
        frame = got[n['t']][0] if n['t'] in got else read(video, n['t'])
        if frame is not None and check(frame, n['face']):
            return (n['t'], frame, tuple(n['face'])), ''
    return None, 'no pause in it shows open eyes, a closed mouth, a level head and no hand near the face'


def still(props_file, out, entry=ENTRY):
    """Draw the cover with Remotion and save it as a JPEG. One at a time, like every render."""
    browser = ['--browser-executable=' + os.environ['REMOTION_BROWSER_EXECUTABLE']] if os.environ.get('REMOTION_BROWSER_EXECUTABLE') else []
    subprocess.run(['npx', 'remotion', 'still', str(entry), 'Cover', str(out), f'--props={props_file}', '--image-format=jpeg', '--jpeg-quality=90', '--overwrite', '--log=error', *browser],
                   check=True, cwd=Path(entry).resolve().parents[1])


def names(out_path, ids=()):
    """Every file one cover is saved as: the path asked for, plus '<id>-cover.jpg' beside it for each other id (the styles of a short)."""
    out_path = Path(out_path)
    return list(dict.fromkeys([out_path, *(out_path.with_name(f'{i}-cover.jpg') for i in ids)]))


def make(video, words, start, end, hook, out_path, brand=None, ids=(), focus=None, notes=None, render=still, public=PUBLIC):
    """Make the cover of one short and return its path, or None when no frame is good enough.

    video and words are the short's own footage and word timings; start and end are the seconds of it to choose from.
    hook goes on the cover word for word. brand is the short's brand (a dict as in its props, or brand.config.json). ids are other
    post ids that share this cover (short-01-energy, ...): each gets a copy named '<id>-cover.jpg'. focus is the short's
    crop keyframes, so the cover is framed as the short is. Reasons for not making one are added to notes.
    """
    import cv2
    out_path, notes = Path(out_path), notes if notes is not None else []
    tag = out_path.name.removesuffix('-cover.jpg')
    hook = (hook or '').strip()
    if not hook:
        notes.append(f'{tag}: no cover was made because the short has no hook line.')
        return None
    picked, why = choose(video, words, start, end)
    if not picked:
        notes.append(f'{tag}: no cover was made ({why}). The platform will pick a frame; choose one there if it is not a good one.')
        return None
    t, frame, face = picked
    fh, fw = frame.shape[:2]
    left, top, cw, ch = crop_box(fw, fh, face, focus_at(t, focus))
    scale = W / cw
    on_cover = [(face[0] - left) * scale, (face[1] - top) * scale, face[2] * scale, face[3] * scale]
    if on_cover[0] < 0 or on_cover[0] + on_cover[2] > W:
        notes.append(f'{tag}: no cover was made because the face is partly outside the vertical crop at the best frame.')
        return None
    plan = layout(hook, on_cover)
    if not plan:
        notes.append(f'{tag}: no cover was made because the hook is too long to stay off the face in 3 lines. Shorten the hook or add a cover in the planner.')
        return None
    run = out_path.parent.parent
    folder = Path(public) / 'covers'
    folder.mkdir(parents=True, exist_ok=True)
    photo = folder / f'{run.name}-{tag}.jpg'
    cv2.imwrite(str(photo), cv2.resize(frame[top:top + ch, left:left + cw], (W, H), interpolation=cv2.INTER_LANCZOS4), [cv2.IMWRITE_JPEG_QUALITY, 95])
    if isinstance(brand, (str, Path)):
        config = json.loads(Path(brand).read_text(encoding='utf-8'))
        brand = {'name': config.get('name'), **(config.get('colors') or {})}
    props = {'photo': photo.relative_to(public).as_posix(), 'title': hook, 'highlight': highlight(hook), 'place': plan['place'], 'top': plan['top'], 'bottom': plan['bottom'], 'logoTop': plan['logoTop'], 'size': plan['size'],
             **({'brand': brand} if brand else {})}
    work = run / 'work' if (run / 'work').is_dir() else out_path.parent
    out_path.parent.mkdir(parents=True, exist_ok=True)
    props_file = work / f'{tag}-cover.json'
    props_file.write_text(json.dumps({**props, 'frame': {'t': round(t, 2), 'face': [round(v) for v in on_cover], 'block': plan['block'], 'lines': plan['lines']}}, indent=2, ensure_ascii=False), encoding='utf-8')
    render(props_file, out_path)
    for other in names(out_path, ids)[1:]:
        shutil.copyfile(out_path, other)
    return out_path


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('video'); p.add_argument('words', help="The short's word timings: a JSON file with a words list"); p.add_argument('out')
    p.add_argument('--hook', help="The title. Default: the hook in --props"); p.add_argument('--props', help="The short's props, for its hook, brand and crop")
    p.add_argument('--start', type=float, default=0.0); p.add_argument('--end', type=float)
    p.add_argument('--ids', nargs='*', default=[], help='Other post ids that share this cover')
    a = p.parse_args(argv)
    words = json.loads(Path(a.words).read_text(encoding='utf-8'))['words']
    props = json.loads(Path(a.props).read_text(encoding='utf-8')) if a.props else {}
    notes = []
    made = make(a.video, words, a.start, a.end if a.end is not None else max(w['end'] for w in words) + 0.5, a.hook or (props.get('hook') or {}).get('text'), a.out,
                props.get('brand') or ROOT / 'brand.config.json', a.ids, props.get('focus'), notes)
    print(f'Cover saved: {made}. Look at it before posting.' if made else notes[-1])


if __name__ == '__main__':
    main()
