import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import learn  # noqa: E402


def post(run, pid, look, **extra):
    return dict(run=run, post=pid, text=extra.pop('text', 'x'), title='', platforms=['instagram'], when=None, kind='quote', look=look, style=None, hook='statement', length=None, hour='12:00', day='Mon', **extra)


class Learn(unittest.TestCase):
    def setUp(self):
        self.old = learn.HOME
        learn.HOME = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(learn.HOME, ignore_errors=True)
        learn.HOME = self.old

    def fill(self, runs, frame=900, bold=500):
        for r in range(runs):
            for pid, look, views in (('q1', 'frame', frame), ('q2', 'bold', bold)):
                learn.append('posts.jsonl', [post(f'r{r}', pid, look)])
                learn.append('results.jsonl', [learn.clean(dict(run=f'r{r}', post=pid, platform='instagram', views=views + r, likes=views // 20, comments=2, shares=3))])

    def test_needs_enough_posts(self):
        self.fill(3)
        self.assertEqual(learn.learn()['picks'], {})
        self.assertEqual(learn.advice({'look': ['bold', 'frame']}, 0), ({}, []))

    def test_picks_a_clear_winner_and_keeps_testing(self):
        self.fill(8)
        pick = learn.learn()['picks']['look']
        self.assertEqual((pick['value'], pick['over'], pick['posts']), ('frame', 'bold', 8))
        use, why = learn.advice({'look': ['bold', 'frame', 'clean']}, 0)
        self.assertEqual(use, {'look': 'frame'})
        self.assertIn('8 posts', why[0])
        use, why = learn.advice({'look': ['bold', 'frame', 'clean']}, 3)
        self.assertEqual(use, {'look': 'clean'}, 'every fourth run tries the least-tested look')

    def test_a_tie_changes_nothing(self):
        self.fill(8, frame=520, bold=500)
        self.assertNotIn('look', learn.learn()['picks'])

    def test_low_views_are_ignored(self):
        self.fill(8, frame=150, bold=90)
        self.assertEqual(learn.learn()['posts_counted'], 0)

    def test_import_matches_by_opening_words(self):
        learn.append('posts.jsonl', [post('r1', 'short-01', None, text='Most marketing companies do it backwards. They start with ads.')])
        f = learn.HOME / 'export.csv'
        f.write_text('Title,Views,Likes,Comments,Shares,Average percentage viewed (%)\n"Most marketing companies do it backwards. They start…","1,840",61,4,9,46.5\nSomething else entirely from another tool,900,1,1,1,20\n')
        got = learn.import_csv(f, 'youtube')
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]['post'], got[0]['views'], got[0]['watch']), ('short-01', 1840, 46.5))

    def test_hook_types_and_bad_numbers(self):
        self.assertEqual(learn.hook_type('Stop paying for leads.'), 'warning')
        self.assertEqual(learn.hook_type('Why is your phone quiet?'), 'question')
        self.assertEqual(learn.hook_type('3 things I would do first'), 'number')
        self.assertEqual(learn.hook_type('Your website is slow.'), 'you')
        with self.assertRaises(ValueError):
            learn.clean(dict(run='r', post='p', platform='x', views=10, watch=140))

    def test_the_style_of_a_short_is_a_dimension_of_its_own(self):
        self.assertIn('variant', learn.DIMENSIONS)
        short = {'id': 'short-01-premium', 'kind': 'short', 'variant': 'premium', 'when': '2027-01-04T12:15', 'seconds': 24, 'text': 'Your site is slow.'}
        self.assertEqual(learn.features(short, {'style': 'overlay'})['variant'], 'premium')
        self.assertIsNone(learn.features({**short, 'variant': None}, {})['variant'], 'a short made in one style has none')
        self.assertIsNone(learn.features({'id': 'quote-01', 'kind': 'quote', 'variant': 'premium'}, {})['variant'], 'only shorts have one')
        # Six posts each, premium well ahead: it becomes the pick, the report names it and advice hands it to run.py.
        posts, results = [], []
        for n in range(12):
            style = 'premium' if n % 2 else 'energy'
            posts.append({'run': f'r{n}', 'post': f'short-01-{style}', 'kind': 'short', 'variant': style, 'title': 'A plain line', 'text': 'A plain line'})
            results.append(learn.clean({'run': f'r{n}', 'post': f'short-01-{style}', 'platform': 'instagram', 'views': 4000 if n % 2 else 1000, 'likes': 160 if n % 2 else 40, 'comments': 8 if n % 2 else 2, 'shares': 8 if n % 2 else 2}))
        learn.append('posts.jsonl', posts); learn.append('results.jsonl', results)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            learned = learn.report()
        self.assertEqual((learned['picks']['variant']['value'], learned['picks']['variant']['over']), ('premium', 'energy'))
        self.assertIn('Shorts variation', said.getvalue())
        styles = ['educational', 'energy', 'premium']
        use, why = learn.advice({'variant': styles}, 0)
        self.assertEqual(use, {'variant': 'premium'})
        self.assertTrue(why[0].startswith('variant: "premium" has beaten "energy"'))
        self.assertEqual(learn.advice({'variant': styles}, 3)[0], {'variant': 'educational'}, 'every fourth run tries the style with the fewest posts')
        self.assertEqual(learn.advice({'look': ['bold']}, 0)[0], {}, 'a run that did not ask about styles is not given one')

    def test_advice_survives_an_incomplete_learned_file(self):
        options = {'look': ['bold', 'frame'], 'style': ['overlay', 'split']}
        f = learn.HOME / 'learned.json'
        learn.HOME.mkdir(exist_ok=True)
        for text in ('{}', '{"updated": "2026-12-01"}', '{"picks": null}', '{"picks": {"look": {}}}', '[]', '{"picks": {"look"', ''):
            f.write_text(text)
            self.assertEqual(learn.advice(options, 0), ({}, []), text)
            self.assertEqual(learn.advice(options, 3), ({}, []), text)
        # A pick written by hand or by an older version: the value is enough to use it. No "tested" table either.
        f.write_text(json.dumps({'picks': {'look': {'value': 'frame'}, 'hour': {'value': 'evening'}}}))
        use, why = learn.advice(options, 0)
        self.assertEqual(use, {'look': 'frame'}, 'a time that is not HH:MM is left alone')
        self.assertIn('"frame"', why[0])
        self.assertEqual(learn.advice(options, 3)[0], {'look': 'bold'}, 'with nothing counted yet, the fourth run still tries another look')

    def test_import_reads_odd_column_names(self):
        learn.append('posts.jsonl', [post('r1', 'short-01', None, text='Most marketing companies do it backwards. They start with ads.'),
                                     post('r1', 'quote-01', 'bold', text='Speed to lead wins the job every single time.')])
        f = learn.HOME / 'export.csv'
        # Upper case, underscores, a blank heading, a title column that is empty while the caption is filled in, and a row with one cell too many.
        f.write_text('\ufeffVIDEO_TITLE,,Description,Video Views,LIKE_COUNT, Comments ,Shares,Avg Watch %\n'
                     ',,"Most marketing companies do it backwards. They start with ads.",2400,80,5,7,51%\n'
                     'Speed to lead wins the job every single time.,,,900,30,1,2,,extra\n', encoding='utf-8')
        got = {g['post']: g for g in learn.import_csv(f, 'instagram')}
        self.assertEqual((got['short-01']['views'], got['short-01']['likes'], got['short-01']['comments'], got['short-01']['watch']), (2400, 80, 5, 51.0))
        self.assertEqual((got['quote-01']['views'], got['quote-01']['shares'], got['quote-01']['watch']), (900, 2, None))
        # Rows named by run and post id, with spaces around the values.
        g = learn.HOME / 'by-id.csv'
        g.write_text('Run,Post ID,Views\n r1 , quote-01 ,1200\n')
        self.assertEqual([(x['post'], x['views']) for x in learn.import_csv(g)], [('quote-01', 1200)])
        with self.assertRaises(SystemExit):
            h = learn.HOME / 'none.csv'; h.write_text('Title,Likes\nSpeed to lead wins the job every single time.,3\n'); learn.import_csv(h)

    def test_short_post_text_does_not_claim_other_rows(self):
        learn.append('posts.jsonl', [post('r1', 'carousel-01', 'bold', text='Swipe.'), post('r1', 'quote-02', 'bold', text='x')])
        f = learn.HOME / 'export.csv'
        f.write_text('Title,Views\nSwipe through our six best exterior remodels of the year,5000\n')
        self.assertEqual(learn.import_csv(f), [])

    def test_one_post_on_four_platforms_counts_once(self):
        # Two runs only. Each post went to four platforms, which must not pass for the 5 posts a choice needs.
        for r in range(2):
            for pid, look, views in (('q1', 'frame', 900), ('q2', 'bold', 500)):
                learn.append('posts.jsonl', [post(f'r{r}', pid, look)])
                learn.append('results.jsonl', [learn.clean(dict(run=f'r{r}', post=pid, platform=pf, views=views, likes=views // 20, comments=2, shares=3)) for pf in ('instagram', 'facebook', 'linkedin', 'tiktok')])
        learned = learn.learn()
        self.assertEqual(learned['posts_counted'], 4)
        self.assertEqual(learned['tested']['look'], {'frame': 2, 'bold': 2})
        self.assertEqual(learned['picks'], {})

    def test_log_reads_old_schedules_and_never_repeats(self):
        run = learn.HOME / 'my-run'; run.mkdir(parents=True)
        (run / 'schedule.json').write_text(json.dumps({'made_with': {'template': 'frame', 'style': 'split'}, 'posts': [
            {'id': 'short-01', 'text': 'Stop guessing.', 'when': '2027-01-04T18:15', 'seconds': 24.5},   # no "kind", as older runs wrote it
            {'id': 'quote-01', 'kind': 'quote', 'text': 'A quote.', 'when': None},
            {'id': 'quote-02', 'kind': 'quote', 'text': 'Off.', 'include': False}]}))
        with contextlib.redirect_stdout(io.StringIO()):
            first, second = learn.log(run), learn.log(run)
        self.assertEqual([(p['post'], p['kind'], p['look'], p['style'], p['length'], p['hour'], p['day']) for p in first],
                         [('short-01', 'short', None, 'split', '20-35s', '18:00', 'Mon'), ('quote-01', 'quote', 'frame', None, None, None, None)])
        self.assertEqual(second, [])

    def test_learn_home_can_be_moved_for_a_trial_run(self):
        with tempfile.TemporaryDirectory() as d:
            out = subprocess.run([sys.executable, '-c', 'import learn; print(learn.HOME)'], cwd=ROOT / 'scripts', env={**os.environ, 'LEARN_HOME': d + '/deep/learn'}, capture_output=True, text=True, check=True)
            self.assertEqual(out.stdout.strip(), d + '/deep/learn')

    def test_retention_says_what_is_missing(self):
        c = learn.HOME / 'empty.csv'
        learn.HOME.mkdir(exist_ok=True)
        c.write_text('Seconds,Audience retention (%)\n')
        with self.assertRaises(SystemExit):
            learn.retention(c, learn.HOME / 'none.json')

    def test_retention_names_the_words(self):
        t = learn.HOME / 'words.json'
        t.write_text(json.dumps({'words': [{'text': w, 'start': i, 'end': i + .9} for i, w in enumerate('one two three four five six seven eight nine ten'.split())]}))
        c = learn.HOME / 'r.csv'
        c.write_text('Seconds,Audience retention (%)\n0,100\n2,95\n4,92\n6,70\n8,68\n10,66\n')
        drops = learn.retention(c, t, top=1)
        self.assertEqual(drops[0]['from'], 4.0)
        self.assertIn('five', drops[0]['said'])



class PerBrand(unittest.TestCase):
    """One client's results never set another client's defaults."""
    def setUp(self):
        import white_label
        self.wl = white_label
        self.old = learn.HOME, learn.BRAND, learn.BRAND_ROOT
        self.root = Path(tempfile.mkdtemp())
        learn.HOME = self.root / 'learn'
        (self.root / 'profiles').mkdir()
        (self.root / 'brand.config.json').write_text(json.dumps({'id': 'first', 'name': 'First Co', 'colors': {'background': '#111827', 'foreground': '#ffffff', 'accent': '#F97316', 'muted': '#9aa7bd'}, 'fonts': {'heading': 'Inter'}}))
        white_label.save_brand({'name': 'Acme Roofing', 'accent': '#22D3EE'}, self.root)
        learn.use_brand(None, self.root)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)
        learn.HOME = self.old[0]
        learn.use_brand(self.old[1], self.old[2])

    def fill(self, winner, loser, runs=8):
        for r in range(runs):
            for pid, look, views in (('q1', winner, 900), ('q2', loser, 500)):
                learn.append('posts.jsonl', [post(f'r{r}', pid, look)])
                learn.append('results.jsonl', [learn.clean(dict(run=f'r{r}', post=pid, platform='instagram', views=views + r, likes=views // 20, comments=2, shares=3))])

    def test_old_results_are_the_first_brands_and_another_brand_starts_empty(self):
        self.fill('frame', 'bold')  # recorded before there was a second brand: directly in learn/
        self.assertTrue((learn.HOME / 'posts.jsonl').is_file())
        self.assertEqual(learn.learn()['picks']['look']['value'], 'frame')
        self.assertEqual(learn.advice({'look': ['bold', 'frame']}, 0)[0], {'look': 'frame'})
        learn.use_brand('acme-roofing', self.root)
        self.assertEqual((learn.home(), learn.rows('posts.jsonl')), (learn.HOME / 'brands' / 'acme-roofing', []))
        self.assertEqual(learn.advice({'look': ['bold', 'frame']}, 0), ({}, []), "the first brand's winner is not this brand's default")
        self.fill('bold', 'frame')
        self.assertEqual(learn.learn()['picks']['look']['value'], 'bold')
        self.assertEqual(learn.advice({'look': ['bold', 'frame']}, 0)[0], {'look': 'bold'})
        learn.use_brand(None, self.root)
        self.assertEqual(learn.advice({'look': ['bold', 'frame']}, 0)[0], {'look': 'frame'})  # and the first brand's are as they were
        self.assertEqual(len(learn.rows('posts.jsonl')), 16)

    def test_old_results_stay_with_the_first_brand_after_another_becomes_active(self):
        self.fill('frame', 'bold', runs=2)
        self.wl.switch('acme-roofing', self.root)  # now the active brand is another one
        self.assertEqual((self.wl.owner(self.root), learn.home(), learn.rows('posts.jsonl')), ('first', learn.HOME / 'brands' / 'acme-roofing', []))
        self.assertEqual((learn.home('first'), len(learn.rows('posts.jsonl', 'first'))), (learn.HOME, 4))

    def test_a_runs_posts_are_recorded_under_the_brand_it_was_made_for(self):
        run = self.root / 'out' / 'runs' / 'roof'
        (run / 'work').mkdir(parents=True)
        (run / 'work' / 'brand.json').write_text(json.dumps({'id': 'acme-roofing'}))
        (run / 'schedule.json').write_text(json.dumps({'made_with': {}, 'posts': [{'id': 'quote-01', 'kind': 'quote', 'text': 'Track every call you get.', 'platforms': ['instagram'], 'when': '2031-01-08T12:15'}]}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(len(learn.log(run)), 1)  # the first brand is the active one, but the run is Acme's
        self.assertEqual([p['run'] for p in learn.rows('posts.jsonl', 'acme-roofing')], ['roof'])
        self.assertFalse((learn.HOME / 'posts.jsonl').exists())

    def test_the_brand_can_come_from_the_command_line_or_the_app(self):
        for env, args, want in (({'LVVE_BRAND': 'acme-roofing'}, [], 'brands/acme-roofing'), ({}, ['--brand', 'acme-roofing'], 'brands/acme-roofing'), ({}, [], '.')):
            code = "import sys, learn\ntry:\n    learn.main(sys.argv[1:])\nexcept SystemExit:\n    pass\nprint(learn.home().relative_to(learn.HOME).as_posix())"
            out = subprocess.run([sys.executable, '-c', code, *args, 'report'], cwd=ROOT / 'scripts', capture_output=True, text=True,
                                 env={**{k: v for k, v in os.environ.items() if k != 'LVVE_BRAND'}, 'LEARN_HOME': str(self.root / 'elsewhere'), **env})
            self.assertEqual(out.stdout.strip().splitlines()[-1], want, out.stderr)


if __name__ == '__main__':
    unittest.main()
