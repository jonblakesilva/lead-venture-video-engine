"""Raw footage in, finished posts out. One command.

  python scripts/run.py footage.mp4 --speaker "Your name"

It makes a folder in out/runs/ with:
  shorts/        vertical clips with captions, one copy per platform
  long/          the cleaned full video with graphics (widescreen footage only)
  cards/         quote cards and a carousel
  schedule.json  every post with its caption and date. Not approved.
  index.html     one page to review, edit and approve everything

Nothing is posted. Open index.html, fix what you want, save the approved schedule over
schedule.json, then send it to HighLevel:
  python scripts/social_drafts.py plan out/runs/NAME/schedule.json --send              saves drafts
  python scripts/social_drafts.py plan out/runs/NAME/schedule.json --send --schedule   schedules them

More from the same footage, each adding render time:
  --shapes feed square wide   other shapes of each short: 4:5 for the feed, square, and widescreen (widescreen footage only)
  --variations 3              each short in three styles (educational, energy, premium). One is scheduled, you can switch on the review page
  --overlays auto|basic|off   graphics floated over you, chosen from what you say

Run it again after a stop and it carries on where it left off. Automatic picks (cuts, clips, quotes)
are a first pass from wording and sound. Watch every video with sound before it goes out.
"""
import argparse, datetime, html, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'public'
sys.path.insert(0, str(Path(__file__).parent))
import bad_takes, clip_candidates, content_pack, export_platforms, learn, level_speech, overlay_plan, variants  # noqa: E402
from multiply_content import sentences  # noqa: E402

LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight']
SHORT_ON = ['instagram', 'facebook', 'tiktok', 'youtube']
IMAGE_ON = ['instagram', 'facebook', 'linkedin']
SHAPES = ['feed', 'square', 'wide']  # extra shapes of a short. Vertical is always made
DEFAULT_VARIANT = 'energy'


def sh(*cmd):
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT)


def py(script, *args):
    sh(sys.executable, ROOT / 'scripts' / script, *args)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


def probe(video):
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)], text=True))
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    turned = any(abs(int(d.get('rotation', 0))) in (90, 270) for d in v.get('side_data_list', []))
    w, h = (v['height'], v['width']) if turned else (v['width'], v['height'])
    return {'width': w, 'height': h, 'duration': float(info['format']['duration'])}


def fix_words(words, vocabulary):
    """Correct names the transcriber gets wrong, from the brand file: {"Corey Ridge": "Quarry Ridge"}."""
    key = lambda t: re.sub(r"[^a-z0-9$%']", '', t.lower())
    fixed = 0
    for wrong, right in (vocabulary or {}).items():
        a, b = [key(t) for t in wrong.split()], right.split()
        if not a or not all(a):
            continue
        i = 0
        while i <= len(words) - len(a):
            if [key(w['text']) for w in words[i:i + len(a)]] == a:
                tail = re.search(r"[.,!?;:]+$", words[i + len(a) - 1]['text'])
                # Spread the right words over the same stretch of time.
                start, end = words[i]['start'], words[i + len(a) - 1]['end']
                step = (end - start) / len(b)
                words[i:i + len(a)] = [{**words[i], 'text': t + (tail.group() if tail and n == len(b) - 1 else ''), 'start': round(start + n * step, 3), 'end': round(start + (n + 1) * step, 3)} for n, t in enumerate(b)]
                fixed += 1
                i += len(b)
            else:
                i += 1
    return fixed


def render_threads():
    """One browser tab per 3 GB of free memory, so a long render is not killed halfway."""
    try:
        free = int(re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text()).group(1)) / 1e6
    except (OSError, AttributeError):
        return str(min(os.cpu_count() or 2, 4))
    return str(max(1, min(os.cpu_count() or 2, int(free // 3))))


def auto_cuts(words, duration, pause=1.0):
    """Cuts safe enough to apply without asking: clear restarts, spoken retakes, "um", dead air and long pauses."""
    cuts = [c for c in bad_takes.detect(words, gap=99) if c['confidence'] == 'high']
    if words:
        if words[0]['start'] > 0.5:
            cuts.append({'start': 0.0, 'end': round(words[0]['start'] - 0.2, 3), 'kind': 'lead-in', 'text': ''})
        if duration - words[-1]['end'] > 0.9:
            cuts.append({'start': round(words[-1]['end'] + 0.5, 3), 'end': round(duration, 3), 'kind': 'tail', 'text': ''})
    for a, b in zip(words, words[1:]):
        if b['start'] - a['end'] > pause:
            cuts.append({'start': round(a['end'] + 0.3, 3), 'end': round(b['start'] - 0.25, 3), 'kind': 'pause', 'text': ''})
    cuts.sort(key=lambda c: c['start'])
    merged = []
    for c in cuts:
        if c['end'] - c['start'] < 0.08:
            continue
        if merged and c['start'] <= merged[-1]['end'] + 0.02:
            merged[-1]['end'] = max(merged[-1]['end'], c['end'])
            merged[-1]['kind'] += '+' + c['kind']
            merged[-1]['text'] = (merged[-1].get('text', '') + ' ' + c.get('text', '')).strip()
        else:
            merged.append({k: c.get(k, '') for k in ('start', 'end', 'kind', 'text')})
    return merged


def pick_clips(words, count, low=18, high=55):
    found = [c for c in clip_candidates.candidates(words, low, high) if not c['needs_context'] and c['ending']['complete']]
    return sorted(found[:count], key=lambda c: c['start'])


def caption(text, limit=420):
    """Post text: the opening of what was said, ending on a full sentence."""
    out = ''
    for part in re.split(r'(?<=[.!?])\s+', text.strip()):
        if out and len(out) + len(part) + 1 > limit:
            break
        out = (out + ' ' + part).strip()
    return out


def title(text, limit=95):
    first = re.split(r'(?<=[.!?])\s+', text.strip())[0].rstrip('.')
    return first if len(first) <= limit else first[:limit].rsplit(' ', 1)[0]


def number(text):
    """A spoken figure as overlay fields, or None. "$18,000" becomes {metric: 18000, prefix: "$"}."""
    found = content_pack.stat(text)
    if not found:
        return None
    value = float(found.strip('$%').replace(',', ''))
    return {'metric': int(value) if value.is_integer() else value, 'prefix': '$' if found.startswith('$') else '', 'suffix': '%' if found.endswith('%') else ''}


def short_props(base, words, speaker, style='overlay', overlays='auto', vocabulary=None, clip=None, skipped=None):
    """Add a hook title, overlays and slow push-ins to plain short props.

    overlay keeps the speaker full screen with graphics floating above. split shows graphics in a panel on top.
    overlays: auto picks from the whole overlay catalog by what is said (overlay_plan.py), basic shows only
    spoken money and percent figures, off adds none. clip is the short's footage, used to keep overlays off the face.
    """
    sents = sentences(words)
    visuals, extra = [], {}
    if sents and style == 'split':
        s = sents[0]
        visuals.append({'start': 0, 'end': round(min(s['end'] + 0.3, 6), 2), 'mode': 'panel', 'scene': {'id': 'typing-animation', 'title': s['text'], 'keyword': content_pack.mark(s['text'])}})
    elif sents:
        extra['hook'] = {'text': sents[0]['text'], 'end': round(min(sents[0]['end'] + 0.4, 6), 2)}
    last = extra['hook']['end'] if 'hook' in extra else (visuals[-1]['end'] if visuals else 0)
    if overlays == 'auto' and style != 'split':
        visuals += overlay_plan.place(overlay_plan.plan(words, 0, base['durationSeconds'], vocabulary, hook_end=last, skipped=skipped), clip)
    for s in sents[1:] if overlays == 'basic' or (overlays == 'auto' and style == 'split') else []:
        n = number(s['text'])
        if n and s['start'] > last + 0.8:
            figure = content_pack.stat(s['text'])
            scene = {'id': 'typing-animation', 'title': s['text'], 'keyword': figure} if style == 'split' else {'id': 'keyword-pill', 'keyword': figure}
            # The panel types out the whole sentence, so it opens with it. A floating figure waits until it is said:
            # it used to open with the sentence too, seconds before the number in a long one.
            said = next((w['start'] for w in words if w['start'] >= s['start'] - 0.01 and figure in w['text']), s['start']) if style != 'split' else s['start'] - 0.1
            visuals.append({'start': round(said, 2), 'end': round(max(s['end'] + 0.6, said + overlay_plan.MIN_ON), 2), 'mode': 'panel' if style == 'split' else 'float', 'scene': scene})
            last = visuals[-1]['end']
    edges = [0] + [x for v in visuals for x in (v['start'], v['end'])] + [base['durationSeconds']]
    effects = [{'start': round(a, 2), 'end': round(min(b, a + 12), 2), 'type': 'push-in', 'amount': 0.08} for a, b in zip(edges[0::2], edges[1::2]) if b - a > 2.5]
    return {**base, **extra, 'visuals': visuals, 'effects': effects, **({'captionPlace': 'seam'} if style == 'split' else {}), 'showBrand': True}


def overlay_note(tag, props, skipped=()):
    """What was floated over one short and why, for the review page."""
    made = overlay_plan.describe(props.get('visuals', []))
    left = [f'{s["trigger"]} "{s["words"]}" at {s["at"]:.1f}s ({s["why"]})' for s in skipped]
    shown = '; '.join(f'{v["scene"]["id"]} "{overlay_plan.text_of(v["scene"])}" at {v["start"]:.1f}s' for v in props.get('visuals', []) if v.get('why'))
    return {'added': made, 'left_out': left, 'note': f'{tag}: {len(made)} overlay(s) added from what is said ({shown}).' + (f' {len(left)} more left out, listed in work/{tag}-overlays.json.' if left else '') + ' Check each against the words.'}


def long_props(base, words, speaker):
    sents = sentences(words)
    overlays = []
    for s in sents:
        number = content_pack.stat(s['text'])
        if number and (not overlays or s['start'] > overlays[-1]['end'] + 6):
            overlays.append({'start': round(s['start'] - 0.15, 2), 'end': round(s['end'] + 0.5, 2), 'scene': {'id': 'typing-animation', 'title': s['text'], 'keyword': number}})
    edges = [0] + [x for o in overlays for x in (o['start'] - 0.2, o['end'] + 0.3)] + [base['durationSeconds']]
    zooms = [{'start': round(a, 2), 'end': round(min(b, a + 14), 2), 'amount': 0.08} for a, b in zip(edges[0::2], edges[1::2]) if b - a > 4]
    lower = [{'start': 1.0, 'end': 5.0, 'name': speaker, 'title': base['brand']['name']}] if speaker and base['durationSeconds'] > 8 else []
    return {**base, 'overlays': overlays, 'zooms': zooms, 'lowerThirds': lower, 'showBrand': True}


def slots(count, start, times):
    """One post per slot, starting the given day."""
    out, day, i = [], start, 0
    while len(out) < count:
        out.append(f'{day.isoformat()}T{times[i % len(times)]}')
        i += 1
        if i % len(times) == 0:
            day += datetime.timedelta(days=1)
    return out


def variant_names(tag, variations=1):
    """{style: file stem} for one short: {None: 'short-01'}, or one name per style with --variations 3."""
    return {s: f'{tag}-{s}' for s in variants.STYLES} if variations == 3 else {None: tag}


def pick_variant(saved, use, why):
    """Which style of each short is scheduled: what this run already chose, then what your results say, then energy."""
    if saved.get('variant') in variants.STYLES:
        return saved['variant'], list(saved.get('variant_why') or [])
    if use.get('variant') in variants.STYLES:
        return use['variant'], [n for n in why if n.startswith('variant:')]
    return DEFAULT_VARIANT, []


def shape_files(run, final, props, shapes, name, notes):
    """The files of one finished short by shape: {'vertical': path, 'feed': path, ...}, paths relative to the run folder.

    final is the leveled upload copy, so every shape carries the same sound. A shape that cannot be made cleanly is
    left out and the reason goes in notes. Files already made are kept, so this is safe to call again.
    """
    files = {'vertical': Path(final).relative_to(run).as_posix()}
    if not shapes:
        return files
    # A short from an older run may have no props file left: export_shapes then says so instead of cropping.
    made = export_platforms.export_shapes(final, Path(final).parent, props if props and Path(props).is_file() else None, tuple(shapes), audio_from=final)
    for shape in shapes:
        if made.get(shape):
            files[shape] = Path(made[shape]).relative_to(run).as_posix()
    for shape, reason in made['skipped'].items():
        notes.append(f'{name}: the {shape} shape was not made: {reason}.')
    return files


def build_schedule(run, shorts, long_video, pack, start, times, timezone, made_with=None, post_all=False):
    """Every post with its words, files and date. A short made in three styles gives three posts in one group:
    the chosen style is scheduled, the other two wait as alternates (include false) unless post_all is set."""
    posts = []
    def add(kind, name, text, media, platforms, **extra):
        posts.append({'id': f'{kind}-{name}', 'kind': kind, 'include': True, 'text': text, 'media': media, 'platforms': platforms, **extra})
    cards = pack and run / 'cards' / pack['template']
    quotes = [(i, q) for i, q in enumerate(pack['quotes'], 1)] if pack else []
    order, queue_s, spare = [], [], []
    if long_video:
        order.append(('long', '01', caption(long_video['text'], 900), [long_video['file']], ['youtube'], {'title': title(long_video['text']), 'video': 'long', 'seconds': long_video.get('seconds')}))
    for i, s in enumerate(shorts, 1):
        common = {'title': title(s['text']), 'video': 'short', 'seconds': round(s['end'] - s['start'], 1)}
        if not s.get('variants'):
            queue_s.append(('short', f'{i:02d}', caption(s['text']), [s['file']], SHORT_ON, {**common, 'files': s.get('files') or {'vertical': s['file']}}))
            continue
        for style, v in s['variants'].items():
            entry = ('short', f'{i:02d}-{style}', caption(s['text']), [v['file']], SHORT_ON, {**common, 'files': v.get('files') or {'vertical': v['file']}, 'variant': style, 'group': f'short-{i:02d}', 'alternate': style != s['variant']})
            (queue_s if style == s['variant'] else spare).append(entry)
    queue_q = [('quote', f'{i:02d}', q['text'], [(cards / f'quote-{i:02d}.png').relative_to(run).as_posix()], IMAGE_ON, {}) for i, q in quotes]
    if pack and pack['carousel']:
        pages = len(pack['carousel']) + (1 if pack.get('cta') else 0)
        queue_q.insert(0, ('carousel', '01', caption(' '.join(c['text'] for c in pack['carousel'][:3])), [(cards / f'carousel-{i:02d}.png').relative_to(run).as_posix() for i in range(1, pages + 1)], IMAGE_ON, {}))
    # Alternate video and image posts so the feed is not three of the same in a row.
    while queue_s or queue_q:
        if queue_s:
            order.append(queue_s.pop(0))
        if queue_q:
            order.append(queue_q.pop(0))
    when = slots(len(order) + len(spare), start, times)
    for (kind, name, text, media, platforms, extra), at in zip(order, when):
        add(kind, name, text, media, platforms, when=at, **extra)
    # The other styles: on the next free slots when every style is posted, else kept out with the date of the one that is scheduled.
    chosen = {p['group']: p['when'] for p in posts if p.get('group')}
    for (kind, name, text, media, platforms, extra), at in zip(spare, when[len(order):]):
        add(kind, name, text, media, platforms, when=at if post_all else chosen[extra['group']], **extra)
        posts[-1]['include'] = bool(post_all)
    return {'approved': False, 'timezone': timezone, 'made_with': made_with or {}, 'note': 'Review every post. Set approved to true only when the words, media and dates are right.', 'posts': posts}


def settle(asked, saved, use, why):
    """The look, shorts style and posting times for this run, and the reasons to show for them.

    What you pass wins. Next comes what this run already chose (so a second go matches the first),
    then what your results say (learn.advice), then the plain default.
    """
    learned = {'template': use.get('look'), 'style': use.get('style'), 'times': [use['hour'][:2] + ':15'] if use.get('hour') else None}
    plain = {'template': 'bold', 'style': 'overlay', 'times': ['12:15']}
    label = {'template': 'look:', 'style': 'style:', 'times': 'time:'}
    out, notes = {}, []
    for key in plain:
        out[key] = asked.get(key) or saved.get(key) or learned[key] or plain[key]
        if asked.get(key):
            continue  # your own choice needs no reason from the results
        reasons = (saved.get('why') or []) if saved.get(key) else why if learned[key] else []
        notes += [n for n in reasons if n.startswith(label[key])]
    return {**out, 'why': notes}, notes


def review_page(run, schedule, report):
    page = (Path(__file__).with_name('run-review.html')).read_text(encoding='utf-8')
    (run / 'index.html').write_text(page.replace('RUN_DATA', json.dumps({'schedule': schedule, 'report': report}).replace('<', r'\u003c')).replace('RUN_NAME', html.escape(run.name)), encoding='utf-8')


def parser():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('video'); p.add_argument('--name', help='Folder name under out/runs. Default: the file name.')
    p.add_argument('--speaker', default=''); p.add_argument('--shorts', type=int, default=3)
    p.add_argument('--template', choices=LOOKS, help='Look of the carousel and quote cards. Default: bold, or what your results say works best')
    p.add_argument('--style', choices=['overlay', 'split'], help='Shorts: graphics floating over you (overlay) or in a panel above you (split). Default: overlay, or what your results say works best')
    p.add_argument('--overlays', choices=['auto', 'basic', 'off'], default='auto', help='Graphics over the speaker in shorts: auto picks from what is said (numbers, reviews, steps, timelines, messages), basic shows only spoken money and percent figures, off shows none')
    p.add_argument('--shapes', nargs='*', default=[], choices=SHAPES, help='Other shapes of each short, on top of vertical: feed (4:5), square (1:1), wide (16:9, widescreen footage only). Default: none. feed and square share one more render per short, wide adds another')
    p.add_argument('--variations', type=int, choices=[1, 3], default=1, help='3 makes each short in three styles (educational, energy, premium): same cut, same words, about three times the render time. One style is scheduled and the other two wait on the review page. Default: 1')
    p.add_argument('--post-all', action='store_true', help='With --variations 3: schedule all three styles of each short, on different days, and make --shapes for all of them')
    p.add_argument('--skip', nargs='*', default=[], choices=['cuts', 'shorts', 'long', 'cards'], help='Parts to leave out')
    p.add_argument('--start', help='First posting day, YYYY-MM-DD. Default: tomorrow.')
    p.add_argument('--times', nargs='+', help='Posting times each day, 24 hour. Default: 12:15, or the hour your results say works best')
    p.add_argument('--no-learn', action='store_true', help='Ignore learn/learned.json and use the plain defaults')
    p.add_argument('--timezone', default='America/New_York'); p.add_argument('--model', help='Transcription model, passed to transcribe.py')
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    source = Path(a.video).resolve()
    if not source.is_file():
        raise SystemExit(f'No such file: {a.video}')
    name = re.sub(r'[^a-zA-Z0-9_-]+', '-', a.name or source.stem).strip('-').lower() or 'run'
    run, pub = ROOT / 'out' / 'runs' / name, PUBLIC / 'runs' / name
    for d in (run, pub, run / 'work'):
        d.mkdir(parents=True, exist_ok=True)
    work, brand = run / 'work', ROOT / 'brand.config.json'
    model = ['--model', a.model] if a.model else []
    cores = render_threads()
    vocabulary = (load(brand).get('vocabulary') or {}) if brand.exists() else {}
    browser = ['--browser-executable=' + os.environ['REMOTION_BROWSER_EXECUTABLE']] if os.environ.get('REMOTION_BROWSER_EXECUTABLE') else []
    report = {'source': source.name, 'notes': []}
    # Defaults come from your own results when there are enough of them (see learn.py). Anything you pass wins.
    options = {'look': LOOKS, 'style': ['overlay', 'split'], **({'variant': variants.STYLES} if a.variations == 3 else {})}
    use, advised = ({}, []) if a.no_learn else learn.advice(options, len({r['run'] for r in learn.rows('posts.jsonl')} - {name}))
    saved = load(work / 'choices.json') if (work / 'choices.json').exists() else {}
    chosen, why = settle({'template': a.template, 'style': a.style, 'times': a.times}, saved, use, advised)
    a.template, a.style, a.times = chosen['template'], chosen['style'], chosen['times']
    if a.variations == 3:
        chosen['variant'], chosen['variant_why'] = pick_variant(saved, use, advised)
        why = why + chosen['variant_why']
    save(work / 'choices.json', chosen)
    report['learned'] = why
    say = lambda msg: print(f'[{name}] {msg}', flush=True)
    info = probe(source)

    # 1. Words
    if not (work / 'transcript.json').exists():
        say('Transcribing'); py('transcribe.py', source, work / 'transcript.json', *model)
    words = load(work / 'transcript.json')['words']
    if len(words) < 12:
        raise SystemExit('Almost no speech was found in this recording, so there is nothing to make posts from.')

    # 2. Sound that drops partway through
    current = source
    change = level_speech.drop(source, words)
    if abs(change) >= 10:
        if not (work / 'leveled.mp4').exists():
            say(f'Speech level changes by {abs(change):.0f} dB partway. Evening it out'); py('level_speech.py', source, work / 'transcript.json', work / 'leveled.mp4')
        current = work / 'leveled.mp4'
        report['notes'].append(f'The recording changed volume by about {abs(change):.0f} dB partway through. It was evened out. Check the microphone before the next take.')

    # 3. Mistakes, dead air and long pauses
    edited, edited_words = pub / 'edited.mp4', work / 'edited.json'
    if not edited.exists():
        cuts = [] if 'cuts' in a.skip else auto_cuts(words, info['duration'])
        save(work / 'cuts.json', {'approved': True, 'cuts': cuts})
        if cuts:
            say(f'Removing {len(cuts)} mistakes and pauses ({sum(c["end"] - c["start"] for c in cuts):.0f}s)'); py('apply_cuts.py', current, work / 'cuts.json', edited)
        else:
            sh('ffmpeg', '-v', 'error', '-y', '-i', current, '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', edited)
        if edited_words.exists():
            edited_words.unlink()
    if not edited_words.exists():
        if load(work / 'cuts.json')['cuts']:
            say('Transcribing the edit'); py('transcribe.py', edited, edited_words, *model)
        else:
            shutil.copy(work / 'transcript.json', edited_words)
    words = load(edited_words)['words']
    fixed = fix_words(words, vocabulary)
    if fixed:
        report['notes'].append(f'{fixed} name(s) or term(s) were corrected from the word list in brand.config.json.')
    report['cuts'] = [c for c in load(work / 'cuts.json')['cuts'] if c.get('text')]
    duration = probe(edited)['duration']

    # 4. Shorts
    shorts = []
    if 'shorts' not in a.skip and a.shorts > 0:
        if not (work / 'clips.json').exists():
            save(work / 'clips.json', pick_clips(words, a.shorts))
        clips = load(work / 'clips.json')
        if not clips:
            report['notes'].append('No section stood on its own well enough for a short. Pick one by hand with clip_candidates.py.')
        styles = list(variant_names('x', a.variations))
        for i, c in enumerate(clips, 1):
            tag = f'short-{i:02d}'
            names = variant_names(tag, a.variations)
            finals = {s: run / 'shorts' / f'{n}-instagram.mp4' for s, n in names.items()}
            start, end = max(0, c['start'] - 0.12), min(duration, c['end'] + 0.35)
            part = [{**w, 'start': round(w['start'] - start, 3), 'end': round(w['end'] - start, 3)} for w in words if w['start'] >= c['start'] - 0.01 and w['end'] <= c['end'] + 0.01]
            if not all(f.exists() for f in finals.values()):
                say(f'Short {i} of {len(clips)}: "{c["opening"]["text"][:60]}"')
                clip = pub / f'{tag}.mp4'
                sh('ffmpeg', '-v', 'error', '-y', '-ss', start, '-i', edited, '-t', end - start, '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', clip)
                save(work / f'{tag}.json', {'words': part})
                focus = []
                try:
                    py('track_speaker.py', clip, work / f'{tag}-focus.json', '--interval', '0.5'); focus = ['--focus', work / f'{tag}-focus.json']
                except subprocess.CalledProcessError:
                    report['notes'].append(f'{tag}: no face was found, so the picture is centered. Check the framing.')
                py('prepare_short.py', clip, work / f'{tag}.json', brand, work / f'{tag}-base.json', '--layout', 'split' if a.style == 'split' else 'full', *focus)
                planned = {}
                for s, n in names.items():
                    if finals[s].exists():
                        continue  # made before a stop
                    # Every style gets the same hook and overlays. Only educational keeps the split panel, as its preset does.
                    kind = 'split' if a.style == 'split' and s in (None, 'educational') else 'overlay'
                    if kind not in planned:
                        left = []
                        planned[kind] = short_props(load(work / f'{tag}-base.json'), part, a.speaker, kind, a.overlays, vocabulary, clip, left)
                        if kind == 'overlay' or not s:
                            save(work / f'{tag}-overlays.json', overlay_note(tag, planned[kind], left))
                    save(work / f'{n}-props.json', variants.preset(planned[kind], s) if s else planned[kind])
                    if s:
                        say(f'Short {i} of {len(clips)}, {s} style')
                    sh('npx', 'remotion', 'render', 'src/index.tsx', 'Short', work / f'{n}.mp4', f'--props={work / f"{n}-props.json"}', '--crf=17', f'--concurrency={cores}', '--overwrite', '--log=error', *browser)
                    shutil.rmtree(work / f'{n}-upload', ignore_errors=True)
                    py('export_platforms.py', work / f'{n}.mp4', work / f'{n}-upload')
                    (run / 'shorts').mkdir(exist_ok=True)
                    for f in sorted((work / f'{n}-upload').iterdir(), key=lambda f: f.name.endswith('-instagram.mp4')):  # the file that marks the short as done goes last
                        shutil.move(str(f), run / 'shorts' / f.name)
                    (work / f'{n}.mp4').unlink()
            if (work / f'{tag}-overlays.json').exists() and load(work / f'{tag}-overlays.json')['added']:
                report.setdefault('overlays', {})[tag] = load(work / f'{tag}-overlays.json')
                report['notes'].append(report['overlays'][tag]['note'])
            # Other shapes, only for what is scheduled: the one short, the chosen style, or every style with --post-all.
            pick = chosen.get('variant') if a.variations == 3 else None
            files = {s: shape_files(run, finals[s], work / f'{names[s]}-props.json', a.shapes if a.post_all or s == pick else [], names[s], report['notes']) for s in styles}
            if a.shapes and any(len(f) > 1 for f in files.values()):
                report.setdefault('shapes', {})[tag] = files[pick]
            short = {'file': files[pick]['vertical'], 'files': files[pick], 'text': ' '.join(w['text'] for w in part), 'start': c['start'], 'end': c['end'], 'hook_score': c['opening']['score']}
            if a.variations == 3:
                short.update(variant=pick, variants={s: {'file': files[s]['vertical'], 'files': files[s]} for s in styles})
            shorts.append(short)

    # 5. Full video
    long_video = None
    if 'long' not in a.skip and info['width'] > info['height'] and duration >= 90:
        final = run / 'long' / f'{name}.mp4'
        if not final.exists():
            say('Full video with graphics (the slowest step)')
            py('prepare_long.py', edited, edited_words, brand, work / 'long-base.json')
            save(work / 'long-props.json', long_props(load(work / 'long-base.json'), words, a.speaker))
            sh('npx', 'remotion', 'render', 'src/index.tsx', 'LongHD', work / 'long.mp4', f'--props={work / "long-props.json"}', '--crf=18', f'--concurrency={cores}', '--overwrite', '--log=error', *browser)
            final.parent.mkdir(exist_ok=True)
            sh('ffmpeg', '-v', 'error', '-y', '-i', work / 'long.mp4', '-c:v', 'libx264', '-preset', 'medium', '-b:v', '8M', '-maxrate', '10M', '-bufsize', '16M', '-pix_fmt', 'yuv420p',
               '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', final)
            (work / 'long.mp4').unlink()
        long_video = {'file': final.relative_to(run).as_posix(), 'text': ' '.join(w['text'] for w in words), 'seconds': round(duration, 1)}

    # 6. Quote cards and a carousel
    pack = None
    if 'cards' not in a.skip:
        if not (run / 'cards' / 'plan.json').exists():
            say('Quote cards and carousel')
            best = shorts and max(shorts, key=lambda s: s['hook_score'])
            section = ['--section', best['start'] - 0.05, best['end'] + 0.05] if best and 3 <= len(sentences([w for w in words if best['start'] - 0.01 <= w['start'] and w['end'] <= best['end'] + 0.01])) <= 8 else []
            try:
                py('content_pack.py', edited, edited_words, run / 'cards', '--speaker', a.speaker, '--template', a.template, *section)
            except subprocess.CalledProcessError:
                report['notes'].append('Cards were not made. Run content_pack.py with --section to choose the part to use.')
        if (run / 'cards' / 'plan.json').exists():
            pack = load(run / 'cards' / 'plan.json')

    # 7. Captions, dates and the review page
    start = datetime.date.fromisoformat(a.start) if a.start else datetime.date.today() + datetime.timedelta(days=1)
    if (run / 'schedule.json').exists() and load(run / 'schedule.json').get('approved'):
        schedule = load(run / 'schedule.json')
        say('schedule.json is already approved, so it was left as it is')
    else:
        schedule = build_schedule(run, shorts, long_video, pack, start, a.times, a.timezone, {'template': pack['template'] if pack else a.template, 'style': a.style, **({'variations': 3} if a.variations == 3 else {})}, a.post_all)
        save(run / 'schedule.json', schedule)
    review_page(run, schedule, report)
    save(work / 'report.json', report)
    say(f'Done: {len(shorts)} shorts, {"1 full video, " if long_video else ""}{len(pack["quotes"]) if pack else 0} quote cards, {"1 carousel, " if pack else ""}{sum(p.get("include") is not False for p in schedule["posts"])} posts planned.')
    say(f'Open {(run / "index.html").relative_to(ROOT)} to review. Nothing has been posted.')
    for n in report['notes']:
        say('Note: ' + n)
    for n in why:
        say('From your results: ' + n)


if __name__ == '__main__':
    main()
