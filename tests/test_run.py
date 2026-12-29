import contextlib, datetime, io, json, os, shutil, sys, tempfile, unittest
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
