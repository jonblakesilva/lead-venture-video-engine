"""Make upload-ready copies of a finished vertical video for YouTube, TikTok and Instagram.

Encoding targets adapted from claude-shorts by Daniel Agrici (MIT, third_party/README.md). Audio is
measured first and then set to -14 LUFS in a second pass, which is steadier than a single pass.
Platforms change their limits, so check their current upload help for length and file size.

Usage: python scripts/export_platforms.py out/short.mp4 out/upload [--platform youtube tiktok instagram]

Other shapes of the same short (see docs/SHORT_RENDER.md):
  python scripts/export_platforms.py out/short.mp4 out/upload --shape vertical feed square wide --props short-props.json
feed is 4:5 for the Facebook and Instagram feed and LinkedIn, square is 1:1, wide is 16:9 from widescreen footage.
A shape that cannot be made cleanly is skipped with the reason. It is never written as a bad crop.
"""
import argparse, json, math, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / 'src' / 'index.tsx'
PRESETS = {
    'youtube': ['-b:v', '12M', '-maxrate', '14M', '-bufsize', '24M', '-b:a', '192k'],
    'tiktok': ['-crf', '18', '-maxrate', '10M', '-bufsize', '20M', '-b:a', '160k'],
    'instagram': ['-b:v', '5M', '-maxrate', '6M', '-bufsize', '12M', '-b:a', '160k'],
}
TARGET = 'loudnorm=I=-14:TP=-1.5:LRA=11'

SHAPES = {'vertical': (1080, 1920), 'feed': (1080, 1350), 'square': (1080, 1080), 'wide': (1920, 1080)}
SHAPE_VIDEO = {
    'feed': ['-b:v', '6M', '-maxrate', '8M', '-bufsize', '12M'],
    'square': ['-b:v', '5M', '-maxrate', '6M', '-bufsize', '12M'],
    'wide': ['-b:v', '8M', '-maxrate', '10M', '-bufsize', '16M'],
}
# Remotion composition for each shape that is drawn again from the short's props. Square is cut from the feed picture.
COMPOSITION = {'feed': 'Short', 'wide': 'Landscape'}
# Shapes to post on each platform, best first. The scheduler takes the first one that was made (best_file).
BEST_SHAPE = {
    'instagram': ['vertical'], 'tiktok': ['vertical'], 'youtube': ['vertical'],
    'facebook': ['feed', 'vertical'], 'linkedin': ['feed', 'square', 'vertical'], 'google': [],
}
# Layout numbers from src/Short.tsx, src/Captions.tsx and src/Logo.tsx, as fractions of the frame height.
LOGO_TOP = {True: 0.075, False: 0.05}  # key: is the frame taller than wide
HOOK_TOP = {True: 0.14, False: 0.16}
CAPTION_BOTTOM = 0.2  # distance of the caption band from the bottom edge in a tall frame
SQUARE_FROM_FEED = 56  # rows cut from the top of the 1080x1350 picture: logo (101 down) and captions (end at 1080) both stay in
# Floating graphics looked at in the 4:5 picture and its square cut (stills of each one over a real short): drawn at the top
# they sit under the logo, inside the cut and above the captions. Whether one also clears the face depends on how tall its
# words make it and where the face is, so that is measured for every short (float_problem). spotlight is not here: its box
# is placed by percent of the 9:16 frame and would point somewhere else.
SAFE_FLOATS = {'keyword-pill', 'stat-pop', 'callout-arrow', 'text-bubble', 'review-stars', 'progress-steps', 'price-slash', 'calendar-fill', 'toast-stack', 'timeline-bar'}
FLOAT_TOP = 0.135     # where src/scenes/overlays.tsx starts a top overlay in the 4:5 frame, as a share of its height
FLOAT_BOTTOM = 0.7    # where a bottom overlay ends
HAIR_ROOM = 0.02      # an overlay may reach this far past the hairline: it touches hair, not the forehead
NAMES = {'keyword-pill': 'keyword', 'stat-pop': 'number card', 'callout-arrow': 'handwritten note', 'text-bubble': 'text messages', 'review-stars': 'review stars',
         'progress-steps': 'steps', 'price-slash': 'price card', 'calendar-fill': 'calendar', 'toast-stack': 'alerts', 'timeline-bar': 'timeline', 'spotlight': 'spotlight box'}


def measure(video):
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', str(video), '-map', '0:a:0', '-af', TARGET + ':print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
    found = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr)
    if not found:
        return None
    data = json.loads(found[-1])
    return None if 'inf' in data['input_i'] else data


def export(video, folder, platforms):
    video, folder = Path(video), Path(folder)
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(video)], text=True))['streams']
    size = next((s['width'], s['height']) for s in info if s['codec_type'] == 'video')
    if size != (1080, 1920):
        raise SystemExit(f'Expected a 1080x1920 video, got {size[0]}x{size[1]}')
    m = measure(video) if any(s['codec_type'] == 'audio' for s in info) else None
    audio = ['-af', f'{TARGET}:measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:measured_LRA={m["input_lra"]}:measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true'] if m else []
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name in platforms:
        out = folder / f'{video.stem}-{name}.mp4'
        if out.exists():
            raise SystemExit(f'{out} exists; not overwriting')
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-c:v', 'libx264', '-preset', 'medium', '-profile:v', 'high', '-pix_fmt', 'yuv420p', *PRESETS[name], *audio,
                        '-c:a', 'aac', '-ar', '48000', '-map_metadata', '-1', '-movflags', '+faststart', str(out)], check=True)
        made.append(out)
    return made


def probe(video):
    """Size, picture length in seconds and audio codec (None when silent) of a video file."""
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)], text=True))
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    a = next((s for s in info['streams'] if s['codec_type'] == 'audio'), None)
    return {'size': (v['width'], v['height']), 'duration': float(v.get('duration') or info['format']['duration']), 'audio': a and a['codec_name']}


def base_name(video):
    """short-01-youtube.mp4 and short-01.mp4 both give short-01."""
    return re.sub(r'-(%s)$' % '|'.join(PRESETS), '', Path(video).stem)


def hook_top(entry=ENTRY):
    """Where the hook title starts in tall and in other frames, read from Short.tsx next to the entry file."""
    try:
        m = re.search(r'top: height \* \(height > width \? ([\d.]+) : ([\d.]+)\)', (Path(entry).parent / 'Short.tsx').read_text(encoding='utf-8'))
    except OSError:
        m = None
    return {True: float(m.group(1)), False: float(m.group(2))} if m else dict(HOOK_TOP)


def hook_numbers(file=ROOT / 'src' / 'hookFit.ts'):
    """HOOK and WIDTHS from src/hookFit.ts, so the title is measured here exactly as it is drawn."""
    hook, widths = {'base': 62, 'min': 36, 'step': 2, 'side': 0.08, 'pad': 30, 'padY': 16, 'lineHeight': 1.15, 'slack': 1.02}, {' ': 0.2}
    try:
        text = Path(file).read_text(encoding='utf-8')
        hook = json.loads(re.search(r'^export const HOOK = (\{.*\});$', text, re.M).group(1))
        widths = json.loads(re.search(r'^export const WIDTHS[^=]*= (\{.*\});$', text, re.M).group(1))
    except (OSError, AttributeError, ValueError):
        pass
    return hook, widths


HOOK, WIDTHS = hook_numbers()


def text_width(text):
    """Width of a run of text in ems of the hook title's type."""
    return sum(WIDTHS.get(ch, 0.65) for ch in text) * HOOK['slack']


def hook_lines(text, room):
    """Lines the text takes in a box `room` ems wide, breaking between words."""
    space = WIDTHS.get(' ', 0.2) * HOOK['slack']
    lines, used = 0, 0.0
    for word in text.split():
        w = text_width(word)
        if used > 0 and used + space + w <= room:
            used += space + w
            continue
        lines += max(1, math.ceil(w / room))
        used = (w % room or room) if w > room else w
    return lines


def hook_fit(text, width, height):
    """(type size in pixels, lines, most lines allowed) for the hook title in a frame: 3 lines when tall or square, 2 when wide."""
    u = min(width, height) / 1080
    most = 2 if width > height else 3
    room = width * (1 - 2 * HOOK['side']) - 2 * HOOK['pad'] * u
    size = HOOK['base']
    lines = hook_lines(text, room / (size * u))
    while lines > most and size > HOOK['min']:
        size -= HOOK['step']
        lines = hook_lines(text, room / (size * u))
    return size * u, lines, most


def float_problem(props, shape='feed'):
    """Why a floating graphic would look wrong in the 4:5 picture (the square is cut from it), or None.

    In that frame overlays are drawn at their plain size, a quarter smaller than on 9:16, so the heights measured for
    the vertical frame (overlay_plan.height) are divided by 1.25. The face is found the same way as for the hook title.
    """
    import overlay_plan
    w, h = SHAPES['feed']
    focus = props.get('focus') or []
    face = 0.45 if not focus else focus[0]['y'] / 100 if float(props.get('sourceAspect') or 0) >= w / h else 0.5
    hair, chin, captions = (face - 0.16 + HAIR_ROOM) * h, (face + 0.16) * h, h * (1 - CAPTION_BOTTOM) - 150
    for v in props.get('visuals') or []:
        scene = v.get('scene') or {}
        kind = scene.get('id')
        if v.get('mode') != 'float' or not kind:
            continue
        name = NAMES.get(kind, kind)
        if kind not in SAFE_FLOATS:
            return f'the {name} graphic is placed for the vertical frame and has not been checked in this shape' if kind != 'spotlight' else 'the spotlight box is placed by percent of the vertical frame and would point at the wrong place in this shape'
        tall = overlay_plan.height(scene) / 1.25
        position = scene.get('position') or 'top'
        top = h * FLOAT_TOP if position == 'top' else h * FLOAT_BOTTOM - tall if position == 'bottom' else h / 2 - tall / 2
        over = min(top + tall, chin) - max(top, hair)
        if over > 0:
            return f'the {name} graphic at {v.get("start", 0):g}s would cover the face in this shape (it is {tall:.0f}px tall at the {position if position in ("top", "bottom") else "middle"} and reaches {over:.0f}px into the face)'
        if top + tall > captions and top < h * (1 - CAPTION_BOTTOM):
            return f'the {name} graphic at {v.get("start", 0):g}s would sit on the captions in this shape'
    return None


def why_not(shape, props, entry=ENTRY):
    """A plain reason this shape would look wrong for these props, or None when it is safe to make."""
    w, h = SHAPES[shape if shape != 'square' else 'feed']
    tall, u = h > w, min(w, h) / 1080
    if shape == 'wide' and float(props.get('sourceAspect') or 0) < 1.5:
        return 'the source footage is not widescreen'
    hook = (props.get('hook') or {}).get('text')
    if hook:
        top = hook_top(entry)[tall] * h
        logo_bottom = LOGO_TOP[tall] * h + 76 * u
        if props.get('showBrand') is not False and top < logo_bottom + 8:
            return f'the hook title would sit on top of the logo in this shape (src/Short.tsx starts it {top:.0f}px down, the logo ends at {logo_bottom:.0f}px)'
        # The title's type shrinks for long text (src/hookFit.ts). Past the smallest size it takes more lines than the shape allows.
        size, lines, most = hook_fit(hook, w, h)
        if lines > most:
            return f'the hook title is too long for this shape: {lines} lines at the smallest type size, and {most} is the most that fits'
        bottom = top + lines * size * HOOK['lineHeight'] + 2 * HOOK['padY'] * u
        focus = props.get('focus') or []
        # Tracked widescreen footage fills the height, so the face keeps its place. Narrower tracked footage is centred on the face.
        face = 0.45 if not focus else focus[0]['y'] / 100 if float(props.get('sourceAspect') or 0) >= w / h else 0.5
        # focus y is the middle of the face. 0.16 of the height above it is the hairline: the title may touch the hair, not the forehead.
        if bottom > (face - 0.16) * h:
            return f'the hook title is {lines} lines here and would cover the face'
    if shape == 'square':
        if props.get('layout', 'full') != 'full' or props.get('captionPlace') == 'seam' or props.get('lowerThird') or props.get('progress'):
            return 'this layout has graphics at the frame edges that a square cut would clip'
        odd = sorted({v.get('scene', {}).get('id') or v.get('mode') or 'graphic' for v in props.get('visuals') or [] if v.get('mode') != 'float'})
        if odd:
            return f'graphics not checked for the square cut: {", ".join(odd)}'
    if shape in ('feed', 'square'):
        return float_problem(props, shape)
    return None


def render_threads():
    """One browser tab per 3 GB of free memory, as scripts/run.py does."""
    try:
        free = int(re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text()).group(1)) / 1e6
    except (OSError, AttributeError):
        return min(os.cpu_count() or 2, 4)
    return max(1, min(os.cpu_count() or 2, int(free // 3)))


def render_command(composition, width, height, props_file, out, entry=ENTRY):
    browser = ['--browser-executable=' + os.environ['REMOTION_BROWSER_EXECUTABLE']] if os.environ.get('REMOTION_BROWSER_EXECUTABLE') else []
    return ['npx', 'remotion', 'render', str(entry), composition, str(out), f'--props={props_file}', f'--width={width}', f'--height={height}',
            '--crf=17', f'--concurrency={render_threads()}', '--overwrite', '--log=error', *browser]


def remotion(composition, width, height, props_file, out, entry=ENTRY):
    """Draw the short again at another size. One at a time: a render needs most of an 8 GB machine."""
    subprocess.run(render_command(composition, width, height, props_file, out, entry), check=True, cwd=Path(entry).resolve().parents[1])


def problem(out, shape, source):
    """What is wrong with a finished file, or None. source is probe() of the short it was made from."""
    got = probe(out)
    if got['size'] != SHAPES[shape]:
        return f'came out {got["size"][0]}x{got["size"][1]}, not {SHAPES[shape][0]}x{SHAPES[shape][1]}'
    if abs(got['duration'] - source['duration']) > 0.1:
        return f'is {got["duration"]:.2f}s long but the short is {source["duration"]:.2f}s'
    if source['audio'] and not got['audio']:
        return 'has no sound'
    return None


def encode(picture, sound, out, shape, crop=None):
    """Upload encode of a picture file with the sound of the finished short. The sound is copied, so loudness stays as it was."""
    codec = probe(sound)['audio']
    audio = [] if not codec else ['-map', '1:a:0', '-c:a', 'copy'] if codec == 'aac' else ['-map', '1:a:0', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000']
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(picture), '-i', str(sound), '-map', '0:v:0', *audio, *(['-vf', crop] if crop else []),
                    '-c:v', 'libx264', '-preset', 'medium', '-profile:v', 'high', '-pix_fmt', 'yuv420p', *SHAPE_VIDEO[shape], '-map_metadata', '-1', '-movflags', '+faststart', '-f', 'mp4', str(out)], check=True)


def export_shapes(short_mp4, out_dir, props=None, shapes=('feed', 'square', 'wide'), audio_from=None, render=None, entry=ENTRY):
    """Other shapes of one finished vertical short: {shape: path or None, 'skipped': {shape: reason}}.

    short_mp4 is the finished 1080x1920 video (short-01.mp4 or short-01-youtube.mp4). Its sound is copied into every
    shape. props is the short's Remotion props (a dict or the path of out/runs/NAME/work/short-0N-props.json).
    vertical returns short_mp4 itself. feed and wide are drawn again from the props, so the hook, logo and captions
    are laid out for that frame. square is cut from the feed picture. A file that is already there and correct is kept.
    """
    short_mp4, out_dir = Path(short_mp4), Path(out_dir).resolve()  # the render runs from the project folder, so paths must be whole
    result, skipped = {s: None for s in shapes}, {}
    result['skipped'] = skipped
    unknown = [s for s in shapes if s not in SHAPES]
    if unknown:
        raise ValueError(f'Unknown shape: {", ".join(unknown)}. Use {", ".join(SHAPES)}.')
    source = probe(short_mp4)
    if source['size'] != SHAPES['vertical']:
        raise ValueError(f'Expected a 1080x1920 video, got {source["size"][0]}x{source["size"][1]}')
    if 'vertical' in shapes:
        result['vertical'] = short_mp4
    name, sound, render = base_name(short_mp4), Path(audio_from or short_mp4), render or remotion
    props_file = None
    if props is not None and not isinstance(props, dict):
        props_file, props = Path(props).resolve(), json.loads(Path(props).read_text(encoding='utf-8'))
    temp = []

    def finish(shape, picture, crop=None):
        out, part = out_dir / f'{name}-{shape}.mp4', out_dir / f'.{name}-{shape}.part'
        temp.append(part)
        encode(picture, sound, part, shape, crop)
        bad = problem(part, shape, source)
        if bad:
            skipped[shape] = f'the {shape} file {bad}'
        else:
            part.replace(out)
            result[shape] = out

    try:
        todo = []
        for shape in (s for s in ('feed', 'square', 'wide') if s in shapes):
            out = out_dir / f'{name}-{shape}.mp4'
            if out.exists() and not problem(out, shape, source):
                result[shape] = out
            elif props is None and not (shape == 'square' and (out_dir / f'{name}-feed.mp4').exists()):
                skipped[shape] = "needs the short's props file to draw it again for this shape. A plain crop of the vertical video would cut off the logo, hook title or captions"
            elif props is not None and why_not(shape, props, entry):
                skipped[shape] = why_not(shape, props, entry)
            else:
                todo.append(shape)
        if not todo:
            return result
        out_dir.mkdir(parents=True, exist_ok=True)
        if props_file is None and props is not None:
            props_file = out_dir / f'.{name}-props.json'
            temp.append(props_file)
            props_file.write_text(json.dumps(props), encoding='utf-8')

        def draw(shape):
            raw = out_dir / f'.{name}-{shape}-render.mp4'
            temp.append(raw)
            try:
                render(COMPOSITION[shape], *SHAPES[shape], props_file, raw, entry)
            except (subprocess.CalledProcessError, OSError) as e:
                return None, f'the render failed ({e})'
            return raw, None

        feed_file = out_dir / f'{name}-feed.mp4'
        if 'feed' in todo or ('square' in todo and not feed_file.exists()):
            raw, failed = draw('feed')
            for shape in (s for s in ('feed', 'square') if s in todo):
                if failed:
                    skipped[shape] = failed
                else:
                    finish(shape, raw, f'crop=1080:1080:0:{SQUARE_FROM_FEED}' if shape == 'square' else None)
        elif 'square' in todo:
            finish('square', feed_file, f'crop=1080:1080:0:{SQUARE_FROM_FEED}')
        if 'wide' in todo:
            raw, failed = draw('wide')
            if failed:
                skipped['wide'] = failed
            else:
                finish('wide', raw)
    finally:
        for f in temp:
            f.unlink(missing_ok=True)
    return result


def best_file(platform, files):
    """The best shape made for a platform: (shape, path), or (None, None). files is the result of export_shapes."""
    for shape in BEST_SHAPE.get(platform, []):
        if files.get(shape):
            return shape, files[shape]
    return None, None


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video'); p.add_argument('folder'); p.add_argument('--platform', nargs='+', choices=list(PRESETS), default=list(PRESETS))
    p.add_argument('--shape', nargs='+', choices=list(SHAPES), default=['vertical'], help='vertical (default) makes one file per platform. feed, square and wide make NAME-feed.mp4 and so on')
    p.add_argument('--props', help="The short's Remotion props file. Needed for feed, square and wide")
    a = p.parse_args()
    made = export(a.video, a.folder, a.platform) if 'vertical' in a.shape else []
    if made:
        print('\n'.join(str(x) for x in made))
    others = [s for s in a.shape if s != 'vertical']
    if others:
        # With the platform copies just made, use their sound so every shape is at the same loudness.
        done = export_shapes(a.video, a.folder, a.props, others, audio_from=made[0] if made else None)
        for s in others:
            if done[s]:
                print(done[s])
        for s, reason in done['skipped'].items():
            print(f'{s} was not made: {reason}', file=sys.stderr)
