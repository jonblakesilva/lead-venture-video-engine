"""run.py --preview: the same clips, words and graphics, fast and small, that can never be sent. Then the final version
made from it. Every render and outside tool is stood in for, so this checks the wiring and the files, not the picture."""
import contextlib, datetime, io, json, os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts scripts/ on the path)
import learn, run, social_drafts
import test_app, test_run

WORDS = 'We waive the setup fee. ' + 'You only pay when the site is live and working for you. ' * 4
PLAN = {'review_required': True, 'template': 'bold', 'speaker': 'Jo', 'handle': '', 'footer': '', 'avatar': '', 'cta': '', 'size': 'portrait',
        'quotes': [{'role': 'quote', 'text': 'We waive the setup fee.', 'highlight': 'setup fee', 'start': 0}], 'carousel': []}


class Flags(unittest.TestCase):
    def test_the_final_command_is_what_it_always_was(self):
        self.assertEqual(run.render_command('Short', 'out.mp4', 'p.json', 17, '2', ['--browser-executable=/chrome']),
                         ['npx', 'remotion', 'render', 'src/index.tsx', 'Short', 'out.mp4', '--props=p.json', '--crf=17', '--concurrency=2', '--overwrite', '--log=error', '--browser-executable=/chrome'])
        self.assertEqual(run.render_command('LongHD', 'long.mp4', 'p.json', 18, '1')[7:9], ['--crf=18', '--concurrency=1'])

    def test_a_preview_is_half_size_rougher_and_encoded_faster(self):
        cmd = run.render_command('Short', 'out.mp4', 'p.json', 17, '2', preview=True)
        self.assertEqual(cmd[:7], ['npx', 'remotion', 'render', 'src/index.tsx', 'Short', 'out.mp4', '--props=p.json'])
        for flag in ('--scale=0.5', '--jpeg-quality=60', '--crf=28', '--x264-preset=veryfast', '--concurrency=2', '--overwrite'):
            self.assertIn(flag, cmd)
        self.assertNotIn('--crf=17', cmd)

    def test_threads_reach_every_render_command(self):
        with mock.patch.object(run, 'render_threads', lambda: '3'):
            self.assertIn('--concurrency=3', run.render_command('Short', 'o', 'p', 17, run.render_threads()))
        with mock.patch.object(run.export_platforms, 'render_threads', lambda: 3):
            self.assertIn('--concurrency=3', run.export_platforms.render_command('Short', 1080, 1350, 'p', 'o'))

    def test_the_options_come_back_without_preview(self):
        a = run.parser().parse_args(['talk.mp4', '--preview', '--speaker', '-Jo Smith', '--shorts', '0', '--shapes', 'feed', 'wide', '--variations', '3', '--times', '09:00', '12:15', '--skip', 'long'])
        args = run.rerun_args(a, 'my-run')
        self.assertNotIn('--preview', args)
        again = run.parser().parse_args(['talk.mp4', *args])
        want = {**vars(a), 'preview': False, 'name': 'my-run'}
        self.assertEqual(vars(again), want)
        self.assertEqual(run.rerun_args(run.parser().parse_args(['talk.mp4', '--preview']), 'x'), ['--name=x'])


class Edits(unittest.TestCase):
    def post(self, id, **more):
        return {'id': id, 'kind': 'short', 'include': True, 'text': 'First words.', 'media': ['m.mp4'], 'platforms': ['instagram', 'tiktok'], 'when': '2030-01-07T12:15', **more}

    def test_only_what_the_person_changed_is_carried(self):
        first = {'posts': [self.post('short-01'), self.post('quote-01')]}
        edited = {'posts': [self.post('short-01', text='My words.', when='2030-02-01T09:00'), self.post('quote-01', include=False), self.post('gone-01', text='x')]}
        new = {'posts': [self.post('short-01', when='2031-05-05T12:15', media=['final.mp4']), self.post('quote-01', when='2031-05-06T12:15')]}
        self.assertEqual(run.keep_edits(new, edited, first), 2)
        self.assertEqual((new['posts'][0]['text'], new['posts'][0]['when'], new['posts'][0]['media']), ('My words.', '2030-02-01T09:00', ['final.mp4']))
        self.assertEqual((new['posts'][1]['include'], new['posts'][1]['when']), (False, '2031-05-06T12:15'))  # its date was not touched, so the new one stays

    def test_three_styles_take_the_edits_of_the_one_previewed(self):
        edited = {'posts': [self.post('short-01', text='My words.', when='2030-02-01T09:00', platforms=['instagram'])]}
        new = {'posts': [self.post(f'short-01-{s}', group='short-01', variant=s, alternate=s != 'energy', include=s == 'energy') for s in ('educational', 'energy', 'premium')]}
        self.assertEqual(run.keep_edits(new, edited, {'posts': [self.post('short-01')]}), 1)
        self.assertEqual({p['text'] for p in new['posts']}, {'My words.'})
        self.assertEqual([p['platforms'] for p in new['posts']], [['instagram']] * 3)
        self.assertEqual([p['when'] for p in new['posts']], ['2030-01-07T12:15', '2030-02-01T09:00', '2030-01-07T12:15'])  # only the scheduled style moves
        self.assertEqual([p['include'] for p in new['posts']], [False, True, False])

    def test_without_the_first_copy_everything_is_kept(self):
        new = {'posts': [self.post('short-01', text='New.', when='2031-01-01T12:15')]}
        run.keep_edits(new, {'posts': [self.post('short-01')]})
        self.assertEqual((new['posts'][0]['text'], new['posts'][0]['when']), ('First words.', '2030-01-07T12:15'))


class Wiring(unittest.TestCase):
    """run.main() with --preview and then without it, in a temp folder."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.tmp = Path(self.dir.name)
        self.old = learn.HOME, run.ROOT, run.PUBLIC
        learn.HOME, run.ROOT, run.PUBLIC = self.tmp / 'learn', self.tmp, self.tmp / 'public'
        self.video = self.tmp / 'talk.mp4'; self.video.write_bytes(b'0')
        self.run = self.tmp / 'out' / 'runs' / 'unit'
        self.work, pub = self.run / 'work', self.tmp / 'public' / 'runs' / 'unit'
        self.work.mkdir(parents=True); pub.mkdir(parents=True)
        self.words = test_run.talk(WORDS)
        (self.work / 'transcript.json').write_text(json.dumps({'words': self.words}))
        (self.work / 'edited.json').write_text(json.dumps({'words': self.words}))
        (self.work / 'cuts.json').write_text(json.dumps({'approved': True, 'cuts': []}))
        (self.work / 'clips.json').write_text(json.dumps([{'start': self.words[0]['start'], 'end': self.words[-1]['end'], 'opening': {'text': 'We waive the setup fee.', 'score': 70}}]))
        (pub / 'edited.mp4').write_bytes(b'0')
        self.renders, self.tools, self.info = [], [], {'width': 1920, 'height': 1080, 'duration': 40.0}

    def tearDown(self):
        learn.HOME, run.ROOT, run.PUBLIC = self.old
        self.dir.cleanup()

    def sh(self, *cmd):
        cmd = [str(c) for c in cmd]
        if cmd[0] == 'ffmpeg':
            self.tools.append('ffmpeg')
            Path(cmd[-1]).parent.mkdir(parents=True, exist_ok=True)
            Path(cmd[-1]).write_bytes(b'clip')
        elif cmd[:3] == ['npx', 'remotion', 'render']:
            props = json.loads(Path(next(c for c in cmd if c.startswith('--props=')).split('=', 1)[1]).read_text())
            self.renders.append({'comp': cmd[4], 'out': Path(cmd[5]).name, 'small': '--scale=0.5' in cmd, 'cmd': cmd, 'style': props.get('style'), 'hook': (props.get('hook') or {}).get('text'), 'words': len(props.get('words', []))})
            Path(cmd[5]).write_bytes(b'render')

    def py(self, script, *args):
        args = [str(x) for x in args]
        self.tools.append(script)
        if script == 'track_speaker.py':
            Path(args[1]).write_text(json.dumps({'focus': [{'t': 0, 'x': 50, 'y': 55}]}))
        elif script == 'prepare_short.py':
            Path(args[3]).write_text(json.dumps({'video': 'runs/unit/short-01.mp4', 'durationSeconds': 30, 'words': json.loads(Path(args[1]).read_text())['words'], 'visuals': [], 'layout': args[5], 'focusX': 50, 'style': 'educational', 'sourceAspect': 1.7778}))
        elif script == 'export_platforms.py':
            Path(args[1]).mkdir()
            for name in ('instagram', 'tiktok', 'youtube'):
                (Path(args[1]) / f'{Path(args[0]).stem}-{name}.mp4').write_bytes(b'upload')
        elif script == 'prepare_long.py':
            Path(args[3]).write_text(json.dumps({'durationSeconds': 120, 'brand': {'name': 'Acme'}}))
        elif script == 'content_pack.py':
            folder = Path(args[2])
            self.cards.append({'folder': folder.relative_to(self.run).as_posix(), 'check': '--check' in args, 'scale': os.environ.get('LVVE_CARD_SCALE')})
            if '--check' not in args:
                folder.mkdir(parents=True)
                (folder / 'plan.json').write_text(json.dumps(PLAN))
            (folder / 'bold').mkdir(exist_ok=True)
            (folder / 'bold' / 'quote-01.png').write_bytes(b'png')
        else:
            raise AssertionError(script)

    def shapes(self, short, out, props, shapes, audio_from=None):
        made = {s: Path(out) / f'{run.export_platforms.base_name(short)}-{s}.mp4' for s in shapes}
        for f in made.values():
            f.write_bytes(b'shape')
        return {**made, 'skipped': {}}

    def go(self, *flags, skip=('long', 'cards')):
        self.renders, self.tools, self.cards = [], [], []
        with mock.patch.object(run, 'sh', self.sh), mock.patch.object(run, 'py', self.py), mock.patch.object(run, 'probe', lambda _: self.info), \
                mock.patch.object(run.level_speech, 'drop', lambda *a: 0), mock.patch.object(run.export_platforms, 'export_shapes', self.shapes), contextlib.redirect_stdout(io.StringIO()) as said:
            run.main([str(self.video), '--name', 'unit', *(['--skip', *skip] if skip else []), '--overlays', 'off', '--no-learn', '--start', '2030-01-07', *flags])
        self.said = said.getvalue()
        return json.loads((self.run / 'schedule.json').read_text())

    def files(self, *folders):
        return sorted(f.relative_to(self.run).as_posix() for d in folders for f in (self.run / d).rglob('*') if f.is_file())

    def test_a_preview_is_one_small_render_in_its_own_folder(self):
        s = self.go('--preview', '--shapes', 'feed', 'square')
        self.assertEqual([(r['comp'], r['out'], r['small']) for r in self.renders], [('Short', 'short-01.mp4', True)])
        self.assertNotIn('export_platforms.py', self.tools)  # no copy per platform
        self.assertEqual(self.files('preview'), ['preview/options.json', 'preview/report.json', 'preview/schedule.json', 'preview/shorts/short-01.mp4'])
        for final in ('shorts', 'long', 'cards'):
            self.assertFalse((self.run / final).exists(), final)
        self.assertEqual((s['preview'], s['approved']), (True, False))
        self.assertEqual([(p['id'], p['media']) for p in s['posts']], [('short-01', ['preview/shorts/short-01.mp4'])])
        self.assertEqual(json.loads((self.run / 'preview' / 'schedule.json').read_text()), s)
        notes = json.loads((self.run / 'preview' / 'report.json').read_text())['notes']
        self.assertIn('Quick preview', notes[0])
        self.assertIn('the feed, square shape(s)', notes[1])
        self.assertIn('copy of each short for every platform', notes[1])
        self.assertIn('Done: quick preview of 1 shorts', self.said)
        saved = json.loads((self.run / 'preview' / 'options.json').read_text())
        self.assertEqual(saved['video'], str(self.video.resolve()))
        self.assertNotIn('--preview', saved['args'])
        self.assertEqual(run.parser().parse_args([saved['video'], *saved['args']]).shapes, ['feed', 'square'])

    def test_three_styles_preview_only_the_one_that_is_scheduled(self):
        s = self.go('--preview', '--variations', '3')
        self.assertEqual([(r['out'], r['style'], r['small']) for r in self.renders], [('short-01-energy.mp4', 'energy', True)])
        self.assertEqual([(p['id'], p['media'], p.get('group')) for p in s['posts']], [('short-01', ['preview/shorts/short-01-energy.mp4'], None)])
        self.assertIn('the other two styles of each short', json.loads((self.run / 'preview' / 'report.json').read_text())['notes'][1])
        # The words changed on the preview reach all three styles of the final.
        s['posts'][0]['text'] = 'My own words.'
        (self.run / 'schedule.json').write_text(json.dumps(s))
        final = self.go('--variations', '3')
        self.assertEqual(sorted(r['style'] for r in self.renders), ['educational', 'energy', 'premium'])
        self.assertFalse(any(r['small'] for r in self.renders))
        self.assertEqual({p['text'] for p in final['posts']}, {'My own words.'})
        self.assertEqual([p['id'] for p in final['posts'] if not p['alternate']], ['short-01-energy'])

    def test_the_full_video_and_cards_wait_or_shrink(self):
        self.info = {'width': 1920, 'height': 1080, 'duration': 120.0}
        s = self.go('--preview', skip=())
        self.assertEqual([r['comp'] for r in self.renders], ['Short'])  # no LongHD render
        self.assertNotIn('prepare_long.py', self.tools)
        self.assertEqual(self.cards, [{'folder': 'preview/cards', 'check': False, 'scale': '0.5'}])
        self.assertNotIn('LVVE_CARD_SCALE', os.environ)
        self.assertEqual([p['media'] for p in s['posts'] if p['kind'] == 'quote'], [['preview/cards/bold/quote-01.png']])
        self.assertFalse((self.run / 'cards').exists()); self.assertFalse((self.run / 'long').exists())
        notes = json.loads((self.run / 'preview' / 'report.json').read_text())['notes']
        self.assertIn('the full video', notes[1]); self.assertIn('full-size cards', notes[1])
        # The final draws the same card plan again at full size and makes the full video.
        final = self.go(skip=())
        self.assertEqual(self.cards, [{'folder': 'cards', 'check': True, 'scale': None}])
        self.assertEqual(json.loads((self.run / 'cards' / 'plan.json').read_text()), PLAN)
        self.assertEqual([r['comp'] for r in self.renders], ['Short', 'LongHD'])
        self.assertEqual([p['media'] for p in final['posts'] if p['kind'] == 'quote'], [['cards/bold/quote-01.png']])
        self.assertEqual([p['kind'] for p in final['posts']].count('long'), 1)

    def test_a_card_plan_without_its_pictures_is_drawn_again(self):
        (self.run / 'cards').mkdir()
        (self.run / 'cards' / 'plan.json').write_text(json.dumps(PLAN))  # the last go stopped before the pictures
        self.go(skip=('long',))
        self.assertEqual(self.cards, [{'folder': 'cards', 'check': True, 'scale': None}])
        self.go(skip=('long',))
        self.assertEqual(self.cards, [])  # the pictures are there now

    def test_the_final_keeps_the_clip_the_graphics_and_the_edits(self):
        s = self.go('--preview')
        self.assertEqual(self.tools, ['ffmpeg', 'track_speaker.py', 'prepare_short.py'])
        self.assertIn('"preview": true', (self.run / 'index.html').read_text())
        # On the review page: new words and a new date. In the work folder: a hook fixed by hand.
        s['posts'][0].update(text='My own words.', when='2030-03-03T09:30')
        (self.run / 'schedule.json').write_text(json.dumps(s))
        props = json.loads((self.work / 'short-01-props.json').read_text())
        props['hook'] = {'text': 'A hook fixed by hand', 'end': 3}
        (self.work / 'short-01-props.json').write_text(json.dumps(props))
        final = self.go()
        self.assertEqual(self.tools, ['export_platforms.py'])  # the clip, the framing and the props were not made again
        self.assertEqual([(r['out'], r['small'], r['hook']) for r in self.renders], [('short-01.mp4', False, 'A hook fixed by hand')])
        self.assertIn('--crf=17', self.renders[0]['cmd'])
        self.assertNotIn('preview', final)
        self.assertFalse(final['approved'])
        post = final['posts'][0]
        self.assertEqual((post['id'], post['text'], post['when'], post['media']), ('short-01', 'My own words.', '2030-03-03T09:30', ['shorts/short-01-instagram.mp4']))
        self.assertEqual(self.files('shorts'), ['shorts/short-01-instagram.mp4', 'shorts/short-01-tiktok.mp4', 'shorts/short-01-youtube.mp4'])
        self.assertTrue((self.run / 'preview' / 'shorts' / 'short-01.mp4').exists())  # the preview stays as a record, apart from the finals
        self.assertIn('1 post(s) keep the words, dates or platforms you changed on the preview.', json.loads((self.work / 'report.json').read_text())['notes'])
        self.assertNotIn('"preview": true', (self.run / 'index.html').read_text())  # the review page is the normal one again

    def test_a_clip_picked_by_hand_is_respected(self):
        self.go('--preview')
        clips = json.loads((self.work / 'clips.json').read_text())
        clips[0]['end'] = self.words[20]['end']  # a shorter pick
        (self.work / 'clips.json').write_text(json.dumps(clips))
        self.go('--preview')  # the preview is drawn again for the new pick
        self.assertEqual(self.tools, ['ffmpeg', 'track_speaker.py', 'prepare_short.py'])
        self.assertEqual([(r['small'], r['words']) for r in self.renders], [(True, 21)])
        self.go()
        self.assertEqual(self.tools, ['export_platforms.py'])
        self.assertEqual([(r['small'], r['words']) for r in self.renders], [(False, 21)])

    def test_a_new_pick_after_the_preview_reaches_the_final(self):
        self.go('--preview')
        clips = json.loads((self.work / 'clips.json').read_text())
        clips[0]['end'] = self.words[20]['end']
        (self.work / 'clips.json').write_text(json.dumps(clips))
        self.go()
        self.assertEqual(self.tools, ['ffmpeg', 'track_speaker.py', 'prepare_short.py', 'export_platforms.py'])
        self.assertEqual([(r['small'], r['words']) for r in self.renders], [(False, 21)])
        self.assertFalse((self.run / 'preview' / 'shorts' / 'short-01.mp4').exists())  # the preview of the old pick is gone

    def test_a_second_preview_is_not_drawn_twice_and_keeps_edits(self):
        s = self.go('--preview')
        s['posts'][0]['text'] = 'My own words.'
        (self.run / 'schedule.json').write_text(json.dumps(s))
        again = self.go('--preview')
        self.assertEqual((self.renders, self.tools), ([], []))
        self.assertEqual((again['posts'][0]['text'], again['preview']), ('My own words.', True))

    def test_a_preview_never_touches_a_finished_run(self):
        final = self.go()
        final['approved'] = True
        (self.run / 'schedule.json').write_text(json.dumps(final))
        before = {f: (self.run / f).read_bytes() for f in self.files('shorts') + ['schedule.json', 'index.html', 'work/report.json']}
        after = self.go('--preview')
        self.assertEqual(after, final)
        self.assertEqual({f: (self.run / f).read_bytes() for f in before}, before)
        self.assertEqual(self.files('shorts'), sorted(f for f in before if f.startswith('shorts/')))
        self.assertTrue(json.loads((self.run / 'preview' / 'schedule.json').read_text())['preview'])
        self.assertEqual([r['small'] for r in self.renders], [True])
        self.assertIn('already has its final version', self.said)
        self.go()  # and the approved schedule is still left alone
        self.assertEqual(json.loads((self.run / 'schedule.json').read_text()), final)

    def test_a_preview_marked_approved_by_hand_is_still_not_final(self):
        s = self.go('--preview')
        (self.run / 'schedule.json').write_text(json.dumps({**s, 'approved': True}))
        final = self.go()
        self.assertEqual((final.get('preview'), final['approved'], final['posts'][0]['media']), (None, False, ['shorts/short-01-instagram.mp4']))


class NeverSent(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.folder = Path(self.dir.name)
        (self.folder / 'preview' / 'shorts').mkdir(parents=True)
        (self.folder / 'preview' / 'shorts' / 'short-01.mp4').write_bytes(b'0')
        self.post = {'id': 'short-01', 'kind': 'short', 'text': 'Watch this.', 'title': 'Watch', 'video': 'short', 'media': ['preview/shorts/short-01.mp4'], 'platforms': ['instagram'], 'when': '2030-01-04T12:15'}

    def tearDown(self):
        self.dir.cleanup()

    def plan(self, schedule, *flags):
        (self.folder / 'schedule.json').write_text(json.dumps(schedule))
        with mock.patch.object(social_drafts, 'send_plan', side_effect=AssertionError('nothing may be sent')), mock.patch.object(social_drafts, 'call', side_effect=AssertionError('no network')), \
                mock.patch.object(social_drafts, 'chosen_accounts', side_effect=AssertionError('stopped before the accounts')), contextlib.redirect_stdout(io.StringIO()):
            social_drafts.main(['plan', str(self.folder / 'schedule.json'), *flags])

    def test_a_preview_is_refused_even_when_marked_approved(self):
        for flags in (['--send'], ['--send', '--schedule']):
            with self.assertRaises(SystemExit) as stop:
                self.plan({'approved': True, 'preview': True, 'timezone': 'UTC', 'posts': [self.post]}, *flags)
            self.assertIn('quick preview', str(stop.exception))

    def test_preview_files_are_refused_without_the_mark(self):
        with self.assertRaises(SystemExit) as stop:
            self.plan({'approved': True, 'timezone': 'UTC', 'posts': [self.post]}, '--send')
        self.assertIn('quick preview', str(stop.exception))

    def test_a_schedule_from_run_py_is_refused(self):
        s = run.into_preview({'approved': True, 'timezone': 'UTC', 'posts': [{**self.post, 'media': ['cards/bold/quote-01.png'], 'files': {'vertical': 'cards/bold/quote-01.png'}}]})
        self.assertEqual((s['preview'], s['approved'], s['posts'][0]['media'], s['posts'][0]['files']), (True, False, ['preview/cards/bold/quote-01.png'], {'vertical': 'preview/cards/bold/quote-01.png'}))
        with self.assertRaises(SystemExit):
            self.plan({**s, 'approved': True}, '--send')


@unittest.skipUnless(shutil.which('node'), 'Node is not installed')
class Banner(unittest.TestCase):
    def draw(self, schedule):
        with tempfile.TemporaryDirectory() as d:
            run.review_page(Path(d), schedule, {'notes': [], 'learned': [], 'cuts': []})
            page = (Path(d) / 'index.html').read_text(encoding='utf-8')
        self.assertIn('Quick preview. Lower quality on purpose. Check the clips and words, then make the final version.', page)
        self.assertRegex(page, r'<main>\s*<div id="preview"[^>]* hidden')  # at the top, and hidden until the page says it is a preview
        scripts = re.findall(r'<script[^>]*>(.*?)</script>', page, re.S)
        tail = ";console.log(JSON.stringify({banner:!!found['#preview']&&found['#preview'].hidden===false,approve:found['#approve'].hidden===true,draft:found['#draft'].textContent||''}))"
        r = subprocess.run(['node', '-e', test_run.DOM_STUB + '\n'.join(scripts) + tail], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def schedule(self, **more):
        post = {'id': 'short-01', 'kind': 'short', 'include': True, 'text': 'Hi.', 'media': ['preview/shorts/short-01.mp4'], 'platforms': ['instagram'], 'when': '2030-01-07T12:15'}
        return {'approved': False, 'timezone': 'UTC', 'posts': [post], **more}

    def test_a_preview_shows_the_banner_and_cannot_be_approved(self):
        self.assertEqual(self.draw(self.schedule(preview=True)), {'banner': True, 'approve': True, 'draft': 'Save my changes'})

    def test_a_final_run_looks_as_before(self):
        self.assertEqual(self.draw(self.schedule()), {'banner': False, 'approve': False, 'draft': ''})


class App(test_app.AppCase):
    def setUp(self):
        super().setUp()
        self.video = self.add_video()

    def start(self, **over):
        return self.call('/api/start', {'file': self.video, 'speaker': 'Jo', 'shorts': 2, 'timezone': 'America/Chicago', **over})

    def argv(self, name):
        self.wait(lambda: (self.root / f'argv-{name}.json').exists(), 'run to start')
        argv = json.loads((self.root / f'argv-{name}.json').read_text())
        (self.root / f'go-{name}').touch()
        self.wait(lambda: all(j['state'] not in ('queued', 'running') for j in self.call('/api/state')[1]['jobs'] if j['name'] == name), 'run to finish')
        return argv

    def test_the_box_adds_the_flag_and_leaving_it_out_does_not(self):
        status, job, _ = self.start(name='quick', preview=True)
        self.assertEqual((status, job['options']['preview']), (202, True))
        self.assertEqual(self.argv('quick')[-1], '--preview')
        self.start(name='full', preview=False)
        self.assertNotIn('--preview', self.argv('full'))
        self.start(name='plain')
        self.assertNotIn('--preview', self.argv('plain'))
        self.assertEqual(self.start(name='odd', preview='yes')[0], 400)

    def test_make_the_final_version_is_the_same_run_without_preview(self):
        run_dir = self.make_run('demo')
        schedule = json.loads((run_dir / 'schedule.json').read_text())
        (run_dir / 'schedule.json').write_text(json.dumps({**schedule, 'preview': True}))
        (run_dir / 'preview').mkdir()
        source = self.root / 'out' / 'uploads' / self.video
        (run_dir / 'preview' / 'options.json').write_text(json.dumps({'video': str(source), 'args': ['--name=other-name', '--speaker=Jo Smith', '--shapes', 'feed', '--variations=3']}))
        runs = {r['name']: r for r in self.call('/api/state')[1]['runs']}
        self.assertTrue(runs['demo']['preview'])
        status, job, _ = self.call('/api/runs/demo/final', {})
        self.assertEqual((status, job['name'], job['state']), (202, 'demo', 'queued'))
        self.assertEqual(self.call('/api/runs/demo/final', {})[0], 409)  # already in line
        self.assertEqual(self.argv('demo'), [str(source), '--name=demo', '--speaker=Jo Smith', '--shapes', 'feed', '--variations=3'])

    def test_final_needs_a_preview_its_video_and_the_app_token(self):
        self.make_run('demo')
        self.assertEqual(self.call('/api/runs/demo/final', {})[0], 409)  # no preview was made
        self.assertEqual(self.call('/api/runs/nope/final', {})[0], 404)
        self.assertEqual(self.call('/api/runs/demo/final', {}, token=False)[0], 403)
        folder = self.root / 'out' / 'runs' / 'demo' / 'preview'
        folder.mkdir()
        for bad in ({'video': str(self.root / 'gone.mp4'), 'args': []}, {'video': str(self.root / 'out' / 'uploads' / self.video), 'args': ['--preview']}, {'args': 'x'}, []):
            (folder / 'options.json').write_text(json.dumps(bad))
            self.assertEqual(self.call('/api/runs/demo/final', {})[0], 409, bad)
        self.assertFalse((self.root / 'argv-demo.json').exists())
        self.assertFalse(self.call('/api/state')[1]['runs'][0].get('preview'))

    def test_the_page_has_the_box_and_the_button(self):
        page = self.call('/')[1].decode()
        self.assertIn('id="quick" checked', page)
        self.assertIn('Quick preview first (a few minutes, lower quality)', page)
        self.assertIn("preview:$('#quick').checked", page)
        self.assertIn('Make the final version', page)
        self.assertIn("'/api/runs/'+name+'/final'", page)
        self.assertIn('v.duration>90', page)


if __name__ == '__main__':
    unittest.main()
