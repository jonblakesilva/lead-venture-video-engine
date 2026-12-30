import contextlib, datetime, io, json, os, re, shutil, sys, tempfile, unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import learn, run, social_drafts


def talk(text, gaps=None):
    out, t = [], 1.0
    for i, w in enumerate(text.split()):
        t += (gaps or {}).get(i, 0.05)
        out.append({'text': w, 'start': round(t, 2), 'end': round(t + .25, 2)}); t += .25
    return out


class Pipeline(unittest.TestCase):
    def test_auto_cuts_only_take_the_safe_ones(self):
        words = talk('We need um the first thing, the first thing is speed. Call us today.', {11: 2.0})
        cuts = run.auto_cuts(words, words[-1]['end'] + 3)
        kinds = ' '.join(c['kind'] for c in cuts)
        for k in ('lead-in', 'filler', 'restart', 'pause', 'tail'):
            self.assertIn(k, kinds)
        self.assertTrue(all(a['end'] < b['start'] for a, b in zip(cuts, cuts[1:])))
        # A medium-confidence guess is never applied on its own.
        self.assertEqual([c for c in run.auto_cuts(talk('If you answer your own phone, run your own estimates, call us.'), 20) if c['text']], [])

    def test_caption_and_title_stop_on_sentences(self):
        text = 'Most companies do it backwards. ' * 30
        self.assertTrue(run.caption(text).endswith('backwards.'))
        self.assertLessEqual(len(run.caption(text)), 420)
        self.assertEqual(run.title(text), 'Most companies do it backwards')

    def test_schedule_alternates_and_stays_unapproved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # The same keys run.main gives every short: where it sits in the edit, so the post can carry its length.
            shorts = [{'file': f'shorts/short-0{i}-instagram.mp4', 'text': 'Hello there. More.', 'start': 10.0 * i, 'end': 10.0 * i + 24.5, 'hook_score': 50} for i in (1, 2)]
            pack = {'template': 'bold', 'cta': 'Follow.', 'quotes': [{'text': 'A quote here.'}], 'carousel': [{'text': 'One.'}, {'text': 'Two.'}, {'text': 'Three.'}]}
            s = run.build_schedule(root, shorts, None, pack, datetime.date(2027, 1, 4), ['12:15'], 'America/New_York')
            self.assertFalse(s['approved'])
            self.assertEqual([p['kind'] for p in s['posts']], ['short', 'carousel', 'short', 'quote'])
            self.assertEqual([p['when'] for p in s['posts']][:2], ['2027-01-04T12:15', '2027-01-05T12:15'])
            self.assertEqual(len(s['posts'][1]['media']), 4)  # three pages and the call to action
            self.assertNotIn('tiktok', s['posts'][1]['platforms'])
            self.assertEqual([p.get('seconds') for p in s['posts']], [24.5, None, 24.5, None])
            self.assertEqual(s['made_with'], {})
            made = run.build_schedule(root, shorts, {'file': 'long/x.mp4', 'text': 'All of it. Every word.', 'seconds': 120.4}, pack, datetime.date(2027, 1, 4), ['12:15'], 'America/New_York', {'template': 'bold', 'style': 'split'})
            self.assertEqual(made['made_with'], {'template': 'bold', 'style': 'split'})
            self.assertEqual((made['posts'][0]['kind'], made['posts'][0]['seconds']), ('long', 120.4))


class LearnedDefaults(unittest.TestCase):
    """run.py takes its look, style and time from learn/learned.json unless told otherwise. Never touches the real learn/ folder."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.tmp = Path(self.dir.name)
        self.old = learn.HOME, run.ROOT, run.PUBLIC
        learn.HOME = self.tmp / 'learn'; learn.HOME.mkdir()
        run.ROOT, run.PUBLIC = self.tmp, self.tmp / 'public'
        pick = lambda value, over: {'value': value, 'over': over, 'by': 1.4, 'posts': 8}
        (learn.HOME / 'learned.json').write_text(json.dumps({'picks': {'look': pick('frame', 'bold'), 'hour': pick('18:00', '12:00')}, 'tested': {'look': {'frame': 8, 'bold': 8}}}))
        self.options = {'look': run.LOOKS, 'style': ['overlay', 'split']}

    def tearDown(self):
        learn.HOME, run.ROOT, run.PUBLIC = self.old
        self.dir.cleanup()

    def test_learned_look_is_the_default_and_a_flag_wins(self):
        use, why = learn.advice(self.options, 0)
        self.assertEqual(use, {'look': 'frame', 'hour': '18:00'})
        chosen, notes = run.settle({'template': None, 'style': None, 'times': None}, {}, use, why)
        self.assertEqual((chosen['template'], chosen['style'], chosen['times']), ('frame', 'overlay', ['18:15']))
        self.assertEqual(len(notes), 2)
        chosen, notes = run.settle({'template': 'clean', 'style': None, 'times': ['09:00']}, {}, use, why)
        self.assertEqual((chosen['template'], chosen['times']), ('clean', ['09:00']))
        self.assertEqual(notes, [], 'no "your results say" note for a choice you made yourself')

    def test_second_go_keeps_the_first_choice(self):
        use, why = learn.advice(self.options, 0)
        first, notes = run.settle({}, {}, use, why)
        # Results moved on (or it is now an every-fourth "try something else" run): the run in progress does not change look.
        again, notes2 = run.settle({}, first, {'look': 'poster'}, ['look: trying "poster" this time'])
        self.assertEqual((again['template'], notes2), ('frame', notes))
        self.assertEqual(run.settle({'template': 'tweet'}, first, use, why)[0]['template'], 'tweet')
        old = {'template': 'notes', 'style': 'split', 'times': ['07:30']}  # choices.json from before reasons were saved
        self.assertEqual(run.settle({}, old, use, why), ({**old, 'why': []}, []))

    def test_no_results_means_plain_defaults(self):
        (learn.HOME / 'learned.json').unlink()
        chosen, notes = run.settle({}, {}, *learn.advice(self.options, 0))
        self.assertEqual(chosen, {'template': 'bold', 'style': 'overlay', 'times': ['12:15'], 'why': []})

    def started(self, *flags):
        """Run main() as far as its choices, then stop before any footage is read."""
        video = self.tmp / 'talk.mp4'; video.write_bytes(b'0')
        class Stop(Exception):
            pass
        def stop(_):
            raise Stop
        with mock.patch.object(run, 'probe', stop), self.assertRaises(Stop):
            run.main([str(video), '--name', 'unit', *flags])
        return json.loads((self.tmp / 'out' / 'runs' / 'unit' / 'work' / 'choices.json').read_text())

    def test_main_uses_learned_look_until_told_otherwise(self):
        first = self.started()
        self.assertEqual((first['template'], first['style'], first['times']), ('frame', 'overlay', ['18:15']))
        self.assertIn('"frame" has beaten "bold"', first['why'][0])
        self.assertEqual(self.started('--template', 'clean')['template'], 'clean', 'an explicit --template wins over results and over the saved choice')
        self.assertEqual(self.started()['template'], 'clean', 'and the run stays with it')

    def test_no_learn_flag_and_every_fourth_run(self):
        self.assertEqual(self.started('--no-learn')['template'], 'bold')
        shutil.rmtree(self.tmp / 'out')
        learn.append('posts.jsonl', [{'run': f'r{i}', 'post': 'quote-01'} for i in range(3)])
        fourth = self.started()
        self.assertNotIn(fourth['template'], ('frame', 'bold'), 'the fourth run tries a look with no posts yet')
        self.assertIn(fourth['template'], run.LOOKS)
        self.assertEqual(fourth['times'], ['12:15'])


class Sending(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); d = Path(self.dir.name)
        (d / 'v.mp4').write_bytes(b'0'); (d / 'a.png').write_bytes(b'0'); (d / 'b.png').write_bytes(b'0')
        self.folder = d
        self.schedule = {'approved': True, 'timezone': 'America/New_York', 'posts': [
            {'id': 'short-01', 'text': 'Watch this.', 'title': 'Watch', 'video': 'short', 'media': ['v.mp4'], 'platforms': ['instagram', 'youtube', 'linkedin', 'x'], 'when': '2027-01-04T12:15'},
            {'id': 'carousel-01', 'text': 'Swipe.', 'media': ['a.png', 'b.png'], 'platforms': ['instagram', 'tiktok', 'google'], 'when': '2027-01-05T12:15'},
            {'id': 'quote-01', 'include': False, 'text': 'Skip me.', 'media': ['a.png'], 'platforms': ['instagram'], 'when': '2027-01-06T12:15'}]}
        self.accounts = {'instagram': 'IG', 'youtube': 'YT', 'linkedin': 'LI', 'tiktok': 'TT', 'google': 'GB'}
        self.now = datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc)

    def tearDown(self):
        self.dir.cleanup()

    def test_drafts_by_default_with_platform_rules(self):
        items, skipped = social_drafts.plan_items(self.schedule, self.accounts, 'U', self.folder, now=self.now)
        by = {(i['post'], i['platform']): i['payload'] for i in items}
        self.assertTrue(all(p['status'] == 'draft' and 'scheduleDate' not in p for p in by.values()))
        self.assertEqual(by[('short-01', 'instagram')]['instagramPostDetails'], {'type': 'reel'})
        self.assertEqual(by[('short-01', 'youtube')]['youtubePostDetails']['type'], 'short')
        self.assertEqual(len(by[('carousel-01', 'instagram')]['media']), 2)
        self.assertEqual(len(by[('carousel-01', 'google')]['media']), 1)
        self.assertNotIn(('carousel-01', 'tiktok'), by)   # pictures cannot go to a video-only platform
        self.assertNotIn(('quote-01', 'instagram'), by)   # switched off in review
        self.assertEqual(len(skipped), 2)

    def test_scheduling_uses_utc_and_refuses_past_dates(self):
        items, _ = social_drafts.plan_items(self.schedule, self.accounts, 'U', self.folder, scheduled=True, now=self.now)
        first = items[0]['payload']
        self.assertEqual((first['status'], first['scheduleDate']), ('scheduled', '2027-01-04T17:15:00.000Z'))
        with self.assertRaises(SystemExit):
            social_drafts.plan_items(self.schedule, self.accounts, 'U', self.folder, scheduled=True, now=datetime.datetime(2027, 1, 5, tzinfo=datetime.timezone.utc))

    def test_missing_media_stops_before_anything_is_sent(self):
        self.schedule['posts'][0]['media'] = ['gone.mp4']
        with self.assertRaises(SystemExit):
            social_drafts.plan_items(self.schedule, self.accounts, 'U', self.folder, now=self.now)

    def test_sending_records_the_posts_for_learning_in_a_temp_folder(self):
        old, learn.HOME = learn.HOME, self.folder / 'learn'
        try:
            (self.folder / 'schedule.json').write_text(json.dumps({**self.schedule, 'made_with': {'template': 'frame', 'style': 'split'}}))
            sent = []
            env = {'HIGHLEVEL_USER_ID': 'U', 'HIGHLEVEL_LOCATION_ID': 'LOC', 'HIGHLEVEL_TOKEN': 'not-a-real-token'}
            with mock.patch.dict(os.environ, env), mock.patch.object(social_drafts, 'send_plan', lambda items, *a, **k: sent.extend(items) or len(items)), \
                    mock.patch.object(social_drafts, 'ACCOUNTS', self.folder / 'none.json'), contextlib.redirect_stdout(io.StringIO()):
                for _ in range(2):  # sending twice records each post once
                    social_drafts.main(['plan', str(self.folder / 'schedule.json'), '--send', '--account', 'instagram=IG', '--account', 'youtube=YT'])
            logged = learn.rows('posts.jsonl')
            # This schedule has no "kind" on its posts (older runs did not write it): the id says what each one is.
            self.assertEqual([(p['post'], p['kind'], p['look'], p['style'], p['hour']) for p in logged],
                             [('short-01', 'short', None, 'split', '12:00'), ('carousel-01', 'carousel', 'frame', None, '12:00')])
            self.assertEqual({p['run'] for p in logged}, {self.folder.name})
            self.assertTrue(sent)
        finally:
            learn.HOME = old


SHORTS = [{'file': 'shorts/short-01-energy-instagram.mp4', 'files': {'vertical': 'shorts/short-01-energy-instagram.mp4', 'feed': 'shorts/short-01-energy-feed.mp4'},
           'text': 'Hello there. More.', 'start': 10.0, 'end': 34.5, 'hook_score': 50, 'variant': 'energy',
           'variants': {s: {'file': f'shorts/short-01-{s}-instagram.mp4', 'files': {'vertical': f'shorts/short-01-{s}-instagram.mp4', **({'feed': 'shorts/short-01-energy-feed.mp4'} if s == 'energy' else {})}}
                        for s in ('educational', 'energy', 'premium')}}]
PACK = {'template': 'bold', 'cta': '', 'quotes': [{'text': 'A quote here.'}], 'carousel': []}


class ShapesAndVariations(unittest.TestCase):
    """Flags, file names, the schedule and the review page's choices. Nothing is rendered."""
    def test_flags_default_to_how_it_was(self):
        a = run.parser().parse_args(['talk.mp4'])
        self.assertEqual((a.shapes, a.variations, a.overlays, a.post_all), ([], 1, 'auto', False))
        a = run.parser().parse_args(['talk.mp4', '--shapes', 'feed', 'wide', '--variations', '3', '--overlays', 'basic', '--post-all'])
        self.assertEqual((a.shapes, a.variations, a.overlays, a.post_all), (['feed', 'wide'], 3, 'basic', True))
        for bad in (['--shapes', 'round'], ['--variations', '2'], ['--overlays', 'lots']):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                run.parser().parse_args(['talk.mp4', *bad])

    def test_names_and_which_style_is_scheduled(self):
        self.assertEqual(run.variant_names('short-01'), {None: 'short-01'})
        self.assertEqual(run.variant_names('short-01', 3), {'educational': 'short-01-educational', 'energy': 'short-01-energy', 'premium': 'short-01-premium'})
        why = ['look: x', 'variant: "premium" has beaten "energy" by 1.3x across 6 posts']
        self.assertEqual(run.pick_variant({}, {}, []), ('energy', []))
        self.assertEqual(run.pick_variant({}, {'variant': 'premium'}, why), ('premium', why[1:]))
        self.assertEqual(run.pick_variant({'variant': 'educational', 'variant_why': ['kept']}, {'variant': 'premium'}, why), ('educational', ['kept']), 'a second go keeps the first choice')
        self.assertEqual(run.pick_variant({}, {'variant': 'loud'}, why)[0], 'energy')

    def test_presets_come_from_variants(self):
        import variants
        base = {'style': 'educational', 'layout': 'full', 'visuals': [{'mode': 'float'}], 'words': [1, 2]}
        self.assertEqual(variants.preset(base, 'energy'), {**base, 'style': 'energy', 'layout': 'full'})
        self.assertEqual(variants.preset(base, 'educational')['layout'], 'split')
        self.assertEqual(variants.preset({**base, 'visuals': []}, 'educational')['layout'], 'full')
        self.assertEqual(base['style'], 'educational', 'the props given are not changed')
        with self.assertRaises(ValueError):
            variants.preset(base, 'loud')

    def test_shape_files_records_what_was_made_and_why_not(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); final = root / 'shorts' / 'short-01-instagram.mp4'
            (root / 'p.json').write_text('{}')
            calls, notes = [], []
            def fake(short, out, props, shapes, audio_from=None):
                calls.append((short, out, props, shapes, audio_from))
                return {'feed': out / 'short-01-feed.mp4', 'square': None, 'wide': None, 'skipped': {'square': 'graphics not checked for the square cut: stat-pop', 'wide': 'the source footage is not widescreen'}}
            with mock.patch.object(run.export_platforms, 'export_shapes', fake):
                self.assertEqual(run.shape_files(root, final, root / 'p.json', [], 'short-01', notes), {'vertical': 'shorts/short-01-instagram.mp4'})
                self.assertEqual((calls, notes), ([], []), 'no extra shape asked for means no extra work')
                files = run.shape_files(root, final, root / 'p.json', ['feed', 'square', 'wide'], 'short-01', notes)
            self.assertEqual(files, {'vertical': 'shorts/short-01-instagram.mp4', 'feed': 'shorts/short-01-feed.mp4'})
            # The leveled upload copy is both the short and the sound, and the files land next to it.
            self.assertEqual(calls, [(final, root / 'shorts', root / 'p.json', ('feed', 'square', 'wide'), final)])
            with mock.patch.object(run.export_platforms, 'export_shapes', fake):
                run.shape_files(root, final, root / 'gone.json', ['feed'], 'short-01', [])
            self.assertIsNone(calls[-1][2], 'no props file left: the exporter is told, and it refuses rather than crops')
            self.assertEqual(notes, ['short-01: the square shape was not made: graphics not checked for the square cut: stat-pop.', 'short-01: the wide shape was not made: the source footage is not widescreen.'])

    def test_schedule_carries_files_and_keeps_two_styles_back(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            plain = run.build_schedule(root, [{'file': 'shorts/short-01-instagram.mp4', 'text': 'Hi there.', 'start': 0, 'end': 20, 'hook_score': 1}], None, None, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
            self.assertEqual((plain['posts'][0]['id'], plain['posts'][0]['media'], plain['posts'][0]['files']), ('short-01', ['shorts/short-01-instagram.mp4'], {'vertical': 'shorts/short-01-instagram.mp4'}))
            self.assertNotIn('variant', plain['posts'][0])
            s = run.build_schedule(root, SHORTS, None, PACK, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
            got = [(p['id'], p['include'], p.get('alternate'), p['when'], p.get('variant'), p.get('group')) for p in s['posts']]
            self.assertEqual(got, [('short-01-energy', True, False, '2027-01-04T12:15', 'energy', 'short-01'), ('quote-01', True, None, '2027-01-05T12:15', None, None),
                                   ('short-01-educational', False, True, '2027-01-04T12:15', 'educational', 'short-01'), ('short-01-premium', False, True, '2027-01-04T12:15', 'premium', 'short-01')])
            self.assertEqual(s['posts'][0]['files'], SHORTS[0]['files'])
            self.assertEqual(s['posts'][0]['media'], ['shorts/short-01-energy-instagram.mp4'], 'media stays the vertical file')
            self.assertEqual(s['posts'][2]['files'], {'vertical': 'shorts/short-01-educational-instagram.mp4'})
            every = run.build_schedule(root, SHORTS, None, PACK, datetime.date(2027, 1, 4), ['12:15'], 'UTC', post_all=True)
            self.assertEqual([(p['id'], p['include'], p['when'][:10]) for p in every['posts']],
                             [('short-01-energy', True, '2027-01-04'), ('quote-01', True, '2027-01-05'), ('short-01-educational', True, '2027-01-06'), ('short-01-premium', True, '2027-01-07')])

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_review_page_switches_style_and_posts_all_three(self):
        import re, subprocess
        page = (Path(run.__file__).with_name('run-review.html')).read_text(encoding='utf-8')
        model = re.search(r'<script id="model">(.*?)</script>', page, re.S).group(1)
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), SHORTS, None, PACK, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
        steps = "model.choose(s,'short-01','premium');snap();model.share(s,'short-01','text','New words.');model.postAll(s,'short-01',true);snap();model.choose(s,'short-01','educational');snap();model.postAll(s,'short-01',false);snap()"
        js = f"{model};const s={json.dumps(s)},out=[];const snap=()=>out.push(s.posts.map(p=>[p.id,p.include,p.alternate??null,p.when,p.text,p.media[0]]));{steps};console.log(JSON.stringify({{out,groups:model.groups(s),main:model.main(s,'short-01').id}}))"
        r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual((got['groups'], got['main']), (['short-01'], 'short-01-educational'))
        state = lambda snap: {row[0]: tuple(row[1:4]) for row in snap}
        a, b, c, e = (state(x) for x in got['out'])
        # Switch: premium takes the date, energy steps back. Still one post for this short.
        self.assertEqual(a, {'short-01-energy': (False, True, '2027-01-04T12:15'), 'quote-01': (True, None, '2027-01-05T12:15'),
                             'short-01-educational': (False, True, '2027-01-04T12:15'), 'short-01-premium': (True, False, '2027-01-04T12:15')})
        # Post all three: the other two go on the next free days after everything else.
        self.assertEqual(b, {'short-01-energy': (True, True, '2027-01-06T12:15'), 'quote-01': (True, None, '2027-01-05T12:15'),
                             'short-01-educational': (True, True, '2027-01-07T12:15'), 'short-01-premium': (True, False, '2027-01-04T12:15')})
        # Switch while all three go out: the two trade dates.
        self.assertEqual((c['short-01-educational'], c['short-01-premium']), ((True, False, '2027-01-04T12:15'), (True, True, '2027-01-07T12:15')))
        self.assertEqual(sum(v[0] for k, v in e.items() if k.startswith('short')), 1)
        self.assertEqual(e['short-01-educational'], (True, False, '2027-01-04T12:15'))
        # The files never move between posts, and the words are shared by the three.
        for snap in got['out']:
            self.assertEqual({row[0]: row[5] for row in snap}, {p['id']: p['media'][0] for p in s['posts']})
        self.assertEqual([row[4] for row in got['out'][-1] if row[0].startswith('short')], ['New words.'] * 3)
        # A run without styles still draws: the page falls back to one card per post.
        self.assertIn("if(p.group){", page)


DOM_STUB = """
const node=()=>{const n={children:[],style:{},classList:{toggle(){}},append(...k){n.children.push(...k)},prepend(){},replaceChildren(...k){n.children=k},setAttribute(k,v){n[k]=v},click(){},focus(){}};return n}
const found={};globalThis.document={createElement:tag=>Object.assign(node(),{tag}),querySelector:q=>found[q]||(found[q]=node())}
globalThis.confirm=()=>true;globalThis.URL={createObjectURL:()=>''};globalThis.Blob=function(){}
const walk=(n,f)=>{if(n&&typeof n==='object'){f(n);(n.children||[]).forEach(c=>walk(c,f))}}
"""


class ReviewPage(unittest.TestCase):
    """The review page's own script, run against a stand-in for the browser. Catches a page that would not draw."""
    def draw(self, schedule, after=''):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            run.review_page(Path(d), schedule, {'notes': ['A note.'], 'learned': [], 'cuts': []})
            page = (Path(d) / 'index.html').read_text(encoding='utf-8')
        scripts = re.findall(r'<script[^>]*>(.*?)</script>', page, re.S)
        self.assertEqual(len(scripts), 2)
        tail = "const all=[];walk(found['#posts'],n=>all.push(n));" + after + ";console.log(JSON.stringify({cards:found['#posts'].children.length,count:found['#count'].textContent,videos:all.filter(n=>n.tag==='video').map(n=>n.src),radios:all.filter(n=>n.type==='radio').length,posts:s.posts.map(p=>[p.id,p.include!==false])}))"
        r = subprocess.run(['node', '-e', DOM_STUB + '\n'.join(scripts) + tail], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_a_run_without_styles_draws_one_card_per_post(self):
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), [{'file': 'shorts/short-01-instagram.mp4', 'files': {'vertical': 'shorts/short-01-instagram.mp4', 'feed': 'shorts/short-01-feed.mp4'}, 'text': 'Hi there.', 'start': 0, 'end': 20, 'hook_score': 1}], None, PACK, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
        got = self.draw({**s, 'posts': [{k: v for k, v in q.items() if k != 'files'} for q in s['posts']]})  # a schedule from before shapes existed has no "files"
        self.assertEqual((got['cards'], got['count'], got['radios']), (2, '2 of 2 posts included', 0))
        self.assertEqual(self.draw(s)['videos'], ['shorts/short-01-instagram.mp4'])

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_three_styles_play_side_by_side_with_a_choice(self):
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), SHORTS, None, PACK, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
        got = self.draw(s)
        self.assertEqual((got['cards'], got['radios'], got['count']), (2, 3, '2 of 2 posts included. 2 other styles kept back'))
        self.assertEqual(sorted(got['videos']), sorted(f'shorts/short-01-{v}-instagram.mp4' for v in ('educational', 'energy', 'premium')))
        # Pick premium with its radio, then tick "Post all three".
        pick = "all.filter(n=>n.type==='radio')[2].onchange();const again=[];walk(found['#posts'],n=>again.push(n));again.find(n=>n.type==='checkbox').checked=true;again.find(n=>n.type==='checkbox').onchange()"
        got = self.draw(s, pick)
        self.assertEqual(got['posts'], [['short-01-energy', True], ['quote-01', True], ['short-01-educational', True], ['short-01-premium', True]])
        self.assertEqual(got['count'], '4 of 4 posts included')


class OneCommandWithoutRendering(unittest.TestCase):
    """run.main() from the shorts step on, with every outside tool stood in for. Checks the wiring, not the picture."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.tmp = Path(self.dir.name)
        self.old = learn.HOME, run.ROOT, run.PUBLIC
        learn.HOME, run.ROOT, run.PUBLIC = self.tmp / 'learn', self.tmp, self.tmp / 'public'
        self.video = self.tmp / 'talk.mp4'; self.video.write_bytes(b'0')
        self.run = self.tmp / 'out' / 'runs' / 'unit'
        work, pub = self.run / 'work', self.tmp / 'public' / 'runs' / 'unit'
        work.mkdir(parents=True); pub.mkdir(parents=True)
        words = talk('We waive the setup fee. ' + 'You only pay when the site is live and working for you. ' * 4)
        (work / 'transcript.json').write_text(json.dumps({'words': words}))
        (work / 'edited.json').write_text(json.dumps({'words': words}))
        (work / 'cuts.json').write_text(json.dumps({'approved': True, 'cuts': []}))
        (work / 'clips.json').write_text(json.dumps([{'start': words[0]['start'], 'end': words[-1]['end'], 'opening': {'text': 'We waive the setup fee.', 'score': 70}}]))
        (pub / 'edited.mp4').write_bytes(b'0')
        self.renders, self.shapes = [], []

    def tearDown(self):
        learn.HOME, run.ROOT, run.PUBLIC = self.old
        self.dir.cleanup()

    def sh(self, *cmd):
        cmd = [str(c) for c in cmd]
        if cmd[0] == 'ffmpeg':
            Path(cmd[-1]).write_bytes(b'clip')
        elif cmd[:3] == ['npx', 'remotion', 'render']:
            props = json.loads(Path(next(c for c in cmd if c.startswith('--props=')).split('=', 1)[1]).read_text())
            self.renders.append((cmd[4], Path(cmd[5]).name, props['style'], props['layout'], (props.get('hook') or {}).get('text'), len(props['words'])))
            Path(cmd[5]).write_bytes(b'render')

    def py(self, script, *args):
        args = [str(x) for x in args]
        if script == 'track_speaker.py':
            Path(args[1]).write_text(json.dumps({'focus': [{'t': 0, 'x': 50, 'y': 55}]}))
        elif script == 'prepare_short.py':
            Path(args[3]).write_text(json.dumps({'video': 'runs/unit/short-01.mp4', 'durationSeconds': 30, 'words': json.loads(Path(args[1]).read_text())['words'], 'visuals': [], 'layout': args[5], 'focusX': 50, 'style': 'educational', 'sourceAspect': 1.7778}))
        elif script == 'export_platforms.py':
            Path(args[1]).mkdir()
            for name in ('instagram', 'tiktok', 'youtube'):
                (Path(args[1]) / f'{Path(args[0]).stem}-{name}.mp4').write_bytes(b'upload')
        else:
            raise AssertionError(script)

    def export_shapes(self, short, out, props, shapes, audio_from=None):
        self.shapes.append((Path(short).name, Path(props).name, shapes, Path(audio_from).name))
        made = {s: Path(out) / f'{run.export_platforms.base_name(short)}-{s}.mp4' for s in shapes if s != 'wide'}
        for f in made.values():
            f.write_bytes(b'shape')
        return {**{s: None for s in shapes}, **made, 'skipped': {'wide': 'the source footage is not widescreen'} if 'wide' in shapes else {}}

    def go(self, *flags):
        info = {'width': 1920, 'height': 1080, 'duration': 40.0}
        with mock.patch.object(run, 'sh', self.sh), mock.patch.object(run, 'py', self.py), mock.patch.object(run, 'probe', lambda _: info), \
                mock.patch.object(run.level_speech, 'drop', lambda *a: 0), mock.patch.object(run.export_platforms, 'export_shapes', self.export_shapes), contextlib.redirect_stdout(io.StringIO()) as said:
            run.main([str(self.video), '--name', 'unit', '--skip', 'long', 'cards', '--overlays', 'off', '--start', '2030-01-07', *flags])
        return json.loads((self.run / 'schedule.json').read_text()), json.loads((self.run / 'work' / 'report.json').read_text()), said.getvalue()

    def test_plain_run_is_one_render_and_no_shapes(self):
        schedule, report, said = self.go()
        self.assertEqual([r[:4] for r in self.renders], [('Short', 'short-01.mp4', 'educational', 'full')])
        self.assertEqual(self.shapes, [])
        self.assertEqual(sorted(f.name for f in (self.run / 'shorts').iterdir()), ['short-01-instagram.mp4', 'short-01-tiktok.mp4', 'short-01-youtube.mp4'])
        post = schedule['posts'][0]
        self.assertEqual((post['id'], post['media'], post['files']), ('short-01', ['shorts/short-01-instagram.mp4'], {'vertical': 'shorts/short-01-instagram.mp4'}))
        self.assertEqual(schedule['made_with'], {'template': 'bold', 'style': 'overlay'})
        self.assertNotIn('shapes', report)
        self.assertIn('1 posts planned', said)
        self.go()
        self.assertEqual(len(self.renders), 1, 'a second go makes nothing again')

    def test_shapes_are_made_after_the_short_and_carry_on_after_a_stop(self):
        schedule, report, _ = self.go('--shapes', 'feed', 'square', 'wide')
        self.assertEqual(self.shapes, [('short-01-instagram.mp4', 'short-01-props.json', ('feed', 'square', 'wide'), 'short-01-instagram.mp4')])
        files = {'vertical': 'shorts/short-01-instagram.mp4', 'feed': 'shorts/short-01-feed.mp4', 'square': 'shorts/short-01-square.mp4'}
        self.assertEqual((schedule['posts'][0]['files'], schedule['posts'][0]['media']), (files, ['shorts/short-01-instagram.mp4']))
        self.assertEqual(report['shapes'], {'short-01': files})
        self.assertIn('short-01: the wide shape was not made: the source footage is not widescreen.', report['notes'])
        self.assertTrue(all((self.run / f).is_file() for f in files.values()))
        self.go('--shapes', 'feed', 'square', 'wide')
        self.assertEqual(len(self.renders), 1, 'the short is not rendered again')

    def test_three_styles_same_cut_one_scheduled(self):
        schedule, report, said = self.go('--variations', '3', '--shapes', 'feed')
        self.assertEqual([r[1:4] for r in self.renders], [('short-01-educational.mp4', 'educational', 'full'), ('short-01-energy.mp4', 'energy', 'full'), ('short-01-premium.mp4', 'premium', 'full')])
        self.assertEqual(len({r[4:] for r in self.renders}), 1, 'the same hook and the same words in all three')
        self.assertEqual(len(list((self.run / 'shorts').glob('short-01-*-*.mp4'))), 10)  # 3 styles x 3 platforms, and one 4:5 file
        # Other shapes only for the style that is scheduled.
        self.assertEqual(self.shapes, [('short-01-energy-instagram.mp4', 'short-01-energy-props.json', ('feed',), 'short-01-energy-instagram.mp4')])
        posts = {p['id']: p for p in schedule['posts']}
        self.assertEqual({k: (p['include'], p['variant'], p['alternate']) for k, p in posts.items()},
                         {'short-01-energy': (True, 'energy', False), 'short-01-educational': (False, 'educational', True), 'short-01-premium': (False, 'premium', True)})
        self.assertEqual(posts['short-01-energy']['files'], {'vertical': 'shorts/short-01-energy-instagram.mp4', 'feed': 'shorts/short-01-energy-feed.mp4'})
        self.assertEqual(posts['short-01-premium']['files'], {'vertical': 'shorts/short-01-premium-instagram.mp4'})
        self.assertEqual(schedule['made_with'], {'template': 'bold', 'style': 'overlay', 'variations': 3})
        self.assertEqual(json.loads((self.run / 'work' / 'choices.json').read_text())['variant'], 'energy')
        self.assertIn('1 posts planned', said)
        # A stop after two styles: only the missing one is rendered.
        for f in (self.run / 'shorts').glob('short-01-premium-*.mp4'):
            f.unlink()
        self.go('--variations', '3', '--shapes', 'feed')
        self.assertEqual([r[1] for r in self.renders[3:]], ['short-01-premium.mp4'])
        # The posts that go out are recorded with their style, so results can pick a winner.
        with contextlib.redirect_stdout(io.StringIO()):
            logged = learn.log(self.run)
        self.assertEqual([(p['post'], p['variant'], p['style']) for p in logged], [('short-01-energy', 'energy', 'overlay')])

    def test_post_all_schedules_three_days_and_makes_shapes_for_each(self):
        schedule, _, said = self.go('--variations', '3', '--shapes', 'feed', '--post-all')
        self.assertEqual(sorted(s[0] for s in self.shapes), ['short-01-educational-instagram.mp4', 'short-01-energy-instagram.mp4', 'short-01-premium-instagram.mp4'])
        self.assertEqual([(p['id'], p['include'], p['when']) for p in schedule['posts']],
                         [('short-01-energy', True, '2030-01-07T12:15'), ('short-01-educational', True, '2030-01-08T12:15'), ('short-01-premium', True, '2030-01-09T12:15')])
        self.assertTrue(all('feed' in p['files'] for p in schedule['posts']))
        self.assertIn('3 posts planned', said)

    def test_results_choose_the_style(self):
        learn.HOME.mkdir()
        (learn.HOME / 'learned.json').write_text(json.dumps({'picks': {'variant': {'value': 'premium', 'over': 'energy', 'by': 1.3, 'posts': 6}}, 'tested': {}}))
        schedule, report, _ = self.go('--variations', '3')
        self.assertEqual([p['id'] for p in schedule['posts'] if p['include']], ['short-01-premium'])
        self.assertEqual(report['learned'], ['variant: "premium" has beaten "energy" by 1.3x across 6 posts'])
        # Without --variations the style advice is not asked for and nothing changes.
        shutil.rmtree(self.run / 'shorts'); (self.run / 'work' / 'choices.json').unlink()
        schedule, report, _ = self.go()
        self.assertEqual((schedule['posts'][0]['id'], report['learned']), ('short-01', []))


class SendingShapes(unittest.TestCase):
    """Each platform gets the shape that suits it, each file is uploaded once, and nothing reaches the planner here."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.folder = d = Path(self.dir.name)
        for name in ('v.mp4', 'f.mp4', 's.mp4', 'a.png'):
            (d / name).write_bytes(name.encode())
        self.post = {'id': 'short-01', 'kind': 'short', 'text': 'Watch this.', 'title': 'Watch', 'video': 'short', 'media': ['v.mp4'], 'files': {'vertical': 'v.mp4', 'feed': 'f.mp4', 'square': 's.mp4'},
                     'platforms': ['instagram', 'facebook', 'linkedin', 'tiktok', 'youtube', 'google'], 'when': '2027-01-04T12:15'}
        self.schedule = {'approved': True, 'timezone': 'America/New_York', 'posts': [self.post, {'id': 'quote-01', 'text': 'Hi.', 'media': ['a.png'], 'platforms': ['instagram', 'facebook'], 'when': '2027-01-05T12:15'}]}
        self.accounts = {p: p.upper() for p in self.post['platforms']}
        self.now = datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc)

    def tearDown(self):
        self.dir.cleanup()

    def chosen(self, schedule=None):
        items, _ = social_drafts.plan_items(schedule or self.schedule, self.accounts, 'U', self.folder, now=self.now)
        return {(i['post'], i['platform']): (i['shape'], [Path(m['url']).name for m in i['payload']['media']]) for i in items}, items

    def test_each_platform_gets_its_best_shape(self):
        by, items = self.chosen()
        self.assertEqual({k[1]: v for k, v in by.items() if k[0] == 'short-01'},
                         {'instagram': ('vertical', ['v.mp4']), 'tiktok': ('vertical', ['v.mp4']), 'youtube': ('vertical', ['v.mp4']), 'facebook': ('feed', ['f.mp4']), 'linkedin': ('feed', ['f.mp4']), 'google': ('vertical', ['v.mp4'])})
        self.assertEqual(by[('quote-01', 'instagram')], (None, ['a.png']))
        # One planner post per platform, each with one account and its own file: nothing has to be split.
        self.assertTrue(all(len(i['payload']['accountIds']) == 1 for i in items))
        self.assertEqual(len(items), 8)
        self.post['files'] = {'vertical': 'v.mp4', 'square': 's.mp4'}
        by, _ = self.chosen()
        self.assertEqual((by[('short-01', 'facebook')], by[('short-01', 'linkedin')]), (('vertical', ['v.mp4']), ('square', ['s.mp4'])))

    def test_a_schedule_without_files_is_sent_as_before_and_keys_do_not_move(self):
        _, with_files = self.chosen()
        old = json.loads(json.dumps(self.schedule)); del old['posts'][0]['files']
        by, without = self.chosen(old)
        self.assertEqual(by[('short-01', 'facebook')], (None, ['v.mp4']))
        self.assertEqual([i['key'] for i in with_files], [i['key'] for i in without], 'adding a shape later never sends a post twice')

    def test_a_missing_shape_file_stops_before_anything_is_sent(self):
        (self.folder / 'f.mp4').unlink()
        with self.assertRaises(SystemExit) as e:
            self.chosen()
        self.assertIn('f.mp4', str(e.exception))

    def test_each_file_is_uploaded_once(self):
        _, items = self.chosen()
        uploads, posts = [], []
        def call(method, path, body=None, **k):
            posts.append(json.loads(body))
            return {'post': {'_id': f'id-{len(posts)}'}}
        said = io.StringIO()
        with mock.patch.object(social_drafts, 'upload', lambda f, base=None: uploads.append(Path(f).name) or f'https://files.example/{Path(f).name}'), \
                mock.patch.object(social_drafts, 'call', call), contextlib.redirect_stdout(said):
            self.assertEqual(social_drafts.send_plan(items, 'LOC', self.folder / 'ledger.json'), 8)
            self.assertEqual(social_drafts.send_plan(items, 'LOC', self.folder / 'ledger.json'), 0)
        self.assertEqual(sorted(uploads), ['a.png', 'f.mp4', 'v.mp4'], 'three files for eight posts')
        sent = {(p['accountIds'][0], p['media'][0]['url']) for p in posts}
        self.assertIn(('FACEBOOK', 'https://files.example/f.mp4'), sent)
        self.assertIn(('INSTAGRAM', 'https://files.example/v.mp4'), sent)
        self.assertEqual(len(posts), 8)
        lines = said.getvalue().splitlines()
        self.assertIn('short-01 (facebook): draft saved, feed file', lines)
        self.assertIn('short-01 (instagram): draft saved, vertical file', lines)
        self.assertIn('quote-01 (instagram): draft saved', lines)
        self.assertIn('short-01 (facebook): already sent, skipped', lines)

    def test_the_dry_run_names_the_shape(self):
        (self.folder / 'schedule.json').write_text(json.dumps(self.schedule))
        said = io.StringIO()
        with mock.patch.object(social_drafts, 'ACCOUNTS', self.folder / 'none.json'), mock.patch.object(social_drafts, 'call', side_effect=AssertionError('no network')), contextlib.redirect_stdout(said):
            social_drafts.main(['plan', str(self.folder / 'schedule.json'), '--account', 'facebook=FB', '--account', 'instagram=IG'])
        lines = said.getvalue().splitlines()
        self.assertTrue(any(re.search(r'facebook\s+short-01\s+1 file\(s\) \[feed\]  Watch this\.', l) for l in lines), lines)
        self.assertTrue(any(re.search(r'instagram\s+short-01\s+1 file\(s\) \[vertical\]  Watch this\.', l) for l in lines), lines)
        self.assertTrue(any(re.search(r'instagram\s+quote-01\s+1 file\(s\)  Hi\.', l) for l in lines), lines)
        import app
        plan = app.plan_summary(lines)
        self.assertEqual(next(p for p in plan['posts'] if p['post'] == 'short-01')['shapes'], {'facebook': '4:5', 'instagram': 'vertical'})
        self.assertNotIn('shapes', next(p for p in plan['posts'] if p['post'] == 'quote-01'))


if __name__ == '__main__':
    unittest.main()


class WordsAndPicks(unittest.TestCase):
    def test_brand_word_list_fixes_names_and_keeps_timing(self):
        words = talk('Then Corey Ridge, went from 55 to 150 reviews.')
        end = words[2]['end']
        self.assertEqual(run.fix_words(words, {'Corey Ridge': 'Quarry Ridge', 'go high level': 'the platform'}), 1)
        self.assertEqual(' '.join(w['text'] for w in words), 'Then Quarry Ridge, went from 55 to 150 reviews.')
        self.assertEqual(words[2]['end'], end)
        self.assertEqual(run.fix_words(words, {}), 0)

    def test_a_phrase_can_become_more_words(self):
        words = talk('How many? 5,201,000, just a guess.')
        run.fix_words(words, {'5,201,000': '50, 200, 1,000'})
        self.assertEqual(' '.join(w['text'] for w in words), 'How many? 50, 200, 1,000, just a guess.')
        self.assertTrue(all(a['end'] <= b['start'] + 1e-6 for a, b in zip(words, words[1:])))

    def test_picker_marks_down_broken_promises_and_unfinished_lists(self):
        import clip_candidates as c
        self.assertEqual(c.loose_ends('Leads sit there. Call them back today.', 'Then do it again'), 0)
        self.assertEqual(c.loose_ends("In the next three minutes I'll show you how.", ''), 30)
        self.assertEqual(c.loose_ends("Here's what you get. A website. A review system.", 'And ads you can'), 25)

    def test_render_threads_is_a_small_whole_number(self):
        self.assertIn(int(run.render_threads()), range(1, 65))


class CoversAndStories(unittest.TestCase):
    def test_cover_goes_with_video_on_instagram_and_facebook_only(self):
        import social_drafts as sd
        folder = Path(tempfile.mkdtemp())
        (folder / 'shorts').mkdir()
        (folder / 'shorts' / 'short-01-cover.jpg').write_bytes(b'x' * 100)
        video = [folder / 'shorts' / 'short-01-instagram.mp4']
        post = {'id': 'short-01', 'kind': 'short', 'cover': 'shorts/short-01-cover.jpg'}
        self.assertEqual(sd.cover_for(post, 'instagram', folder, video), {'cover': str(folder / 'shorts' / 'short-01-cover.jpg')})
        self.assertEqual(sd.cover_for(post, 'facebook', folder, video)['cover'], str(folder / 'shorts' / 'short-01-cover.jpg'))
        self.assertEqual(sd.cover_for(post, 'youtube', folder, video), {})
        self.assertEqual(sd.cover_for(post, 'instagram', folder, [folder / 'cards' / 'quote-01.png']), {})
        self.assertEqual(sd.cover_for({**post, 'cover': 'shorts/missing.jpg'}, 'instagram', folder, video), {})
        self.assertEqual(sd.cover_for({'id': 'x', 'kind': 'short'}, 'instagram', folder, video), {})

    def test_send_uploads_the_cover_once_and_sets_the_thumbnail(self):
        import social_drafts as sd
        folder = Path(tempfile.mkdtemp())
        v, c = folder / 'a.mp4', folder / 'a-cover.jpg'
        v.write_bytes(b'v'); c.write_bytes(b'c')
        sent, ups = [], []
        old = sd.upload, sd.call
        sd.upload = lambda f, base=None: ups.append(Path(f).name) or f'https://files/{Path(f).name}'
        sd.call = lambda method, path, body=None, **k: sent.append(json.loads(body)) or {'post': {'id': 'p'}}
        try:
            items = [{'post': 'short-01', 'platform': pf, 'key': pf, 'when': None, 'shape': None, 'cover': str(c),
                      'payload': {'accountIds': ['a'], 'summary': 's', 'status': 'draft', 'media': [{'url': str(v), 'type': 'video/mp4'}]}} for pf in ('instagram', 'facebook')]
            self.assertEqual(sd.send_plan(items, 'loc', folder / 'ledger.json'), 2)
        finally:
            sd.upload, sd.call = old
        self.assertEqual(sorted(ups), ['a-cover.jpg', 'a.mp4'], 'each file uploaded once')
        self.assertTrue(all(b['media'][0]['thumbnail'] == 'https://files/a-cover.jpg' and b['media'][0]['url'] == 'https://files/a.mp4' for b in sent))

    def test_preview_edits_keep_per_platform_text(self):
        new = {'posts': [{'id': 'short-01', 'text': 'a', 'texts': {'instagram': {'text': 'a'}}}]}
        edited = {'posts': [{'id': 'short-01', 'text': 'a', 'texts': {'instagram': {'text': 'my words'}}}]}
        run.keep_edits(new, edited)
        self.assertEqual(new['posts'][0]['texts']['instagram']['text'], 'my words')
