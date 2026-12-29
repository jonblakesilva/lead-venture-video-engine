"""Build a private local review bundle from approved copy."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

EFFECTS = {
    'rise':'transform:translateY(12%)', 'slide':'transform:translateX(15%)',
    'circle':'clip-path:circle(0% at 50% 50%)', 'wipe':'clip-path:inset(0 100% 0 0)',
    'fold':'transform:perspective(1600px) rotateY(65deg)', 'focus':'filter:blur(32px)',
    'spin':'transform:rotate(-12deg) scale(.75)', 'zoom':'transform:scale(1.35)',
    'iris':'clip-path:ellipse(0% 70% at center)',
    'diamond':'clip-path:polygon(50% 50%,50% 50%,50% 50%,50% 50%)',
    'curtain':'clip-path:inset(0 50%)',
    'shutter':'clip-path:inset(50% 0)',
    'corner':'clip-path:inset(0 100% 100% 0 round 40%)',
    'peel':'clip-path:polygon(0 0,0 0,0 0,0 0)',
    'door':'transform-origin:left;transform:perspective(1200px) rotateY(-85deg)',
    'hinge':'transform-origin:top;transform:perspective(1200px) rotateX(-85deg)',
    'swing':'transform-origin:top left;transform:rotate(70deg)',
    'pendulum':'transform-origin:50% -100%;transform:rotate(-22deg)',
    'stamp':'transform:scale(2) rotate(15deg);filter:contrast(300%)',
    'paper':'transform:translateY(70%) skewX(25deg)',
    'squash':'transform:scale(1.25,.1)',
    'stretch':'transform:scale(.2,1.5)',
    'flash':'filter:brightness(5) blur(8px)',
    'ink':'filter:grayscale(1) contrast(4)',
    'negative':'filter:invert(1)',
    'warm':'filter:sepia(1) saturate(4)',
    'spectrum':'filter:hue-rotate(270deg)',
    'dusk':'filter:brightness(.1) saturate(0)',
    'tunnel':'transform:scale(.08);filter:blur(14px)',
    'drift':'transform:translate(-35%,-30%) rotate(8deg)',
    'tumble':'transform:translateY(-60%) rotate(-90deg)',
    'flyby':'transform:perspective(1200px) translateZ(700px) rotateY(-45deg)',
}


def keyframes(name, initial):
    final = 'none'
    if 'circle(' in initial:
        final = 'circle(75% at 50% 50%)'
    elif 'ellipse(' in initial:
        final = 'ellipse(75% 75% at center)'
    elif 'polygon(' in initial:
        final = 'polygon(50% -50%,150% 50%,50% 150%,-50% 50%)' if name == 'diamond' else 'polygon(0 0,100% 0,100% 100%,0 100%)'
    elif 'inset(' in initial:
        final = 'inset(0)'
    return '@keyframes '+name+'{from{opacity:0;'+initial+'}to{opacity:1;clip-path:'+final+'}}'


def build(plan, folder, draft=False):
    slides = plan['slides']
    seconds = plan.get('seconds', 4)
    if plan.get('approved') is not True and not (draft and plan.get('style') == 'letter'):
        raise ValueError('Approve copy or request a letter draft')
    if type(seconds) != int or not 1 <= seconds <= 60:
        raise ValueError('Approve copy and choose 1–60 seconds per slide')
    duration = seconds * len(slides)
    timeline, clips = [], []
    for i, slide in enumerate(slides):
        start = i * seconds
        effect = slide.get('effect', list(EFFECTS)[i % len(EFFECTS)])
        if effect not in EFFECTS:
            raise ValueError('Unknown effect')
        filename = f'slide-{i+1:02}.png'
        timeline.append(dict(start=start, end=start+seconds, file=filename, effect=effect,
                             title=slide['headline'], text=slide.get('body','')))
        clips.append(f'<img id="card{i}" class="clip" data-track-index="0" data-start="{start}" '
                     f'data-duration="{seconds}" src="{filename}" style="animation:{effect} .5s '
                     f'cubic-bezier(.2,.8,.2,1) both">')
    css = ''.join(keyframes(k,v)
                  for k,v in EFFECTS.items())
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#101827}}img{{position:absolute;inset:0}}{css}</style></head>
<body><div data-composition-id="deck" data-no-timeline data-start="0" data-duration="{duration}"
 data-width="1080" data-height="1350">{''.join(clips)}</div></body></html>"""
    (folder/'index.html').write_text(page)
    blocks = [s['title']+'\n'+s['text'] for s in timeline]
    exports = dict(timeline=timeline, post='\n\n'.join(blocks),
                   email=dict(subject=timeline[0]['title'], body='\n\n'.join([timeline[0]['text'], *blocks[1:]])),
                   chapters=[dict(seconds=s['start'], title=s['title']) for s in timeline])
    (folder/'copy.json').write_text(json.dumps(exports, ensure_ascii=False, indent=2))
    (folder/'review.html').write_text(Path(__file__).with_name('review.html').read_text().replace(
        'DECK_DATA', json.dumps(timeline).replace('<', r'\u003c')))

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('plan')
    p.add_argument('folder', type=Path)
    p.add_argument('--brand', default='profiles/lead-venture.example.json')
    p.add_argument('--font', required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--render', action='store_true')
    mode.add_argument('--draft-letter', action='store_true')
    a = p.parse_args()
    a.folder.mkdir(parents=True)
    subprocess.run([sys.executable,'scripts/carousel.py',a.plan,a.brand,a.folder,'--font',a.font]+(['--draft-letter'] if a.draft_letter else []),check=True)
    build(json.loads(Path(a.plan).read_text()),a.folder,a.draft_letter)
    if a.render:
        subprocess.run(['node_modules/.bin/hyperframes','render',a.folder,'--strict','--workers','2',
                        '--fps','24','-o',(a.folder/'film.mp4').resolve()],check=True)
