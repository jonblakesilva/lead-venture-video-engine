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

Run it again after a stop and it carries on where it left off. Automatic picks (cuts, clips, quotes)
are a first pass from wording and sound. Watch every video with sound before it goes out.
"""
import argparse, datetime, html, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'public'
sys.path.insert(0, str(Path(__file__).parent))
import bad_takes, clip_candidates, content_pack, learn, level_speech  # noqa: E402
from multiply_content import sentences  # noqa: E402

LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight']
SHORT_ON = ['instagram', 'facebook', 'tiktok', 'youtube']
IMAGE_ON = ['instagram', 'facebook', 'linkedin']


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


def short_props(base, words, speaker, style='overlay'):
    """Add a hook title, big numbers and slow push-ins to plain short props.

    overlay keeps the speaker full screen with graphics floating above. split shows graphics in a panel on top.
    """
    sents = sentences(words)
    visuals, extra = [], {}
    if sents and style == 'split':
        s = sents[0]
        visuals.append({'start': 0, 'end': round(min(s['end'] + 0.3, 6), 2), 'mode': 'panel', 'scene': {'id': 'typing-animation', 'title': s['text'], 'keyword': content_pack.mark(s['text'])}})
    elif sents:
        extra['hook'] = {'text': sents[0]['text'], 'end': round(min(sents[0]['end'] + 0.4, 6), 2)}
    last = extra['hook']['end'] if 'hook' in extra else (visuals[-1]['end'] if visuals else 0)
    for s in sents[1:]:
        n = number(s['text'])
        if n and s['start'] > last + 0.8:
            scene = {'id': 'typing-animation', 'title': s['text'], 'keyword': content_pack.stat(s['text'])} if style == 'split' else {'id': 'keyword-pill', 'keyword': content_pack.stat(s['text'])}
            visuals.append({'start': round(s['start'] - 0.1, 2), 'end': round(s['end'] + 0.6, 2), 'mode': 'panel' if style == 'split' else 'float', 'scene': scene})
            last = visuals[-1]['end']
    edges = [0] + [x for v in visuals for x in (v['start'], v['end'])] + [base['durationSeconds']]
    effects = [{'start': round(a, 2), 'end': round(min(b, a + 12), 2), 'type': 'push-in', 'amount': 0.08} for a, b in zip(edges[0::2], edges[1::2]) if b - a > 2.5]
    return {**base, **extra, 'visuals': visuals, 'effects': effects, **({'captionPlace': 'seam'} if style == 'split' else {}), 'showBrand': True}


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


def build_schedule(run, shorts, long_video, pack, start, times, timezone, made_with=None):
    posts = []
    def add(kind, name, text, media, platforms, **extra):
        posts.append({'id': f'{kind}-{name}', 'kind': kind, 'include': True, 'text': text, 'media': media, 'platforms': platforms, **extra})
    cards = pack and run / 'cards' / pack['template']
    quotes = [(i, q) for i, q in enumerate(pack['quotes'], 1)] if pack else []
    order = []
    if long_video:
        order.append(('long', '01', caption(long_video['text'], 900), [long_video['file']], ['youtube'], {'title': title(long_video['text']), 'video': 'long', 'seconds': long_video.get('seconds')}))
    queue_s = [('short', f'{i:02d}', caption(s['text']), [s['file']], SHORT_ON, {'title': title(s['text']), 'video': 'short', 'seconds': round(s['end'] - s['start'], 1)}) for i, s in enumerate(shorts, 1)]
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
    for (kind, name, text, media, platforms, extra), when in zip(order, slots(len(order), start, times)):
        add(kind, name, text, media, platforms, when=when, **extra)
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


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('video'); p.add_argument('--name', help='Folder name under out/runs. Default: the file name.')
    p.add_argument('--speaker', default=''); p.add_argument('--shorts', type=int, default=3)
    p.add_argument('--template', choices=LOOKS, help='Look of the carousel and quote cards. Default: bold, or what your results say works best')
    p.add_argument('--style', choices=['overlay', 'split'], help='Shorts: graphics floating over you (overlay) or in a panel above you (split). Default: overlay, or what your results say works best')
    p.add_argument('--skip', nargs='*', default=[], choices=['cuts', 'shorts', 'long', 'cards'], help='Parts to leave out')
    p.add_argument('--start', help='First posting day, YYYY-MM-DD. Default: tomorrow.')
    p.add_argument('--times', nargs='+', help='Posting times each day, 24 hour. Default: 12:15, or the hour your results say works best')
    p.add_argument('--no-learn', action='store_true', help='Ignore learn/learned.json and use the plain defaults')
    p.add_argument('--timezone', default='America/New_York'); p.add_argument('--model', help='Transcription model, passed to transcribe.py')
    a = p.parse_args(argv)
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
    use, why = ({}, []) if a.no_learn else learn.advice({'look': LOOKS, 'style': ['overlay', 'split']}, len({r['run'] for r in learn.rows('posts.jsonl')} - {name}))
    chosen, why = settle({'template': a.template, 'style': a.style, 'times': a.times}, load(work / 'choices.json') if (work / 'choices.json').exists() else {}, use, why)
    a.template, a.style, a.times = chosen['template'], chosen['style'], chosen['times']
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
        for i, c in enumerate(clips, 1):
            tag = f'short-{i:02d}'
            final = run / 'shorts' / f'{tag}-instagram.mp4'
            start, end = max(0, c['start'] - 0.12), min(duration, c['end'] + 0.35)
            part = [{**w, 'start': round(w['start'] - start, 3), 'end': round(w['end'] - start, 3)} for w in words if w['start'] >= c['start'] - 0.01 and w['end'] <= c['end'] + 0.01]
            if not final.exists():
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
                save(work / f'{tag}-props.json', short_props(load(work / f'{tag}-base.json'), part, a.speaker, a.style))
                sh('npx', 'remotion', 'render', 'src/index.tsx', 'Short', work / f'{tag}.mp4', f'--props={work / f"{tag}-props.json"}', '--crf=17', f'--concurrency={cores}', '--overwrite', '--log=error', *browser)
                shutil.rmtree(work / f'{tag}-upload', ignore_errors=True)
                py('export_platforms.py', work / f'{tag}.mp4', work / f'{tag}-upload')
                (run / 'shorts').mkdir(exist_ok=True)
                for f in (work / f'{tag}-upload').iterdir():
                    shutil.move(str(f), run / 'shorts' / f.name)
                (work / f'{tag}.mp4').unlink()
            shorts.append({'file': final.relative_to(run).as_posix(), 'text': ' '.join(w['text'] for w in part), 'start': c['start'], 'end': c['end'], 'hook_score': c['opening']['score']})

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
        schedule = build_schedule(run, shorts, long_video, pack, start, a.times, a.timezone, {'template': pack['template'] if pack else a.template, 'style': a.style})
        save(run / 'schedule.json', schedule)
    review_page(run, schedule, report)
    save(work / 'report.json', report)
    say(f'Done: {len(shorts)} shorts, {"1 full video, " if long_video else ""}{len(pack["quotes"]) if pack else 0} quote cards, {"1 carousel, " if pack else ""}{len(schedule["posts"])} posts planned.')
    say(f'Open {(run / "index.html").relative_to(ROOT)} to review. Nothing has been posted.')
    for n in report['notes']:
        say('Note: ' + n)
    for n in why:
        say('From your results: ' + n)


if __name__ == '__main__':
    main()
