import hashlib, http.server, json, tempfile, threading, unittest
from pathlib import Path
from helpers import HAS_FFMPEG, ROOT, make_video, run, words
import creative_plans, import_template, multiply_content, performance, reference_import, sound_library

TALK = 'Speed to lead wins the job. We answered 40 calls in March. <1.4> Reply in five minutes. Most owners wait a day and lose the work to someone faster.'


class Multiplier(unittest.TestCase):
    def setUp(self):
        self.words = words(TALK)
        self.plan = {'approved': True, 'titles': [{'text': 'Why speed to lead wins the job', 'evidence': 'Speed to lead wins the job'}],
                     'description': {'text': 'How answering 40 calls changed a month.', 'evidence': ['We answered 40 calls in March']},
                     'chapters': [{'start': 0, 'title': 'Speed to lead', 'evidence': 'speed to lead wins the job'}, {'start': 5.2, 'title': 'Reply in five minutes', 'evidence': 'Reply in five minutes'}],
                     'posts': [{'platform': 'linkedin', 'text': 'Reply in 5 minutes.', 'evidence': 'Reply in five minutes'}], 'emails': [], 'blog_outline': {}}

    def test_grounded_plan_passes_and_exports(self):
        self.assertEqual(multiply_content.check(self.plan, self.words), [])
        with tempfile.TemporaryDirectory() as d:
            files = multiply_content.export(self.plan, d)
            self.assertIn('chapters.txt', files)
            self.assertEqual((Path(d) / 'chapters.txt').read_text(), '0:00 Speed to lead\n0:05 Reply in five minutes\n')
            self.assertFalse(json.loads((Path(d) / 'content.json').read_text())['published'])

    def test_invented_number_quote_and_timestamp_are_rejected(self):
        bad = json.loads(json.dumps(self.plan))
        bad['titles'][0]['text'] = 'How we booked 300 jobs'
        bad['posts'][0]['evidence'] = 'We tripled our revenue'
        bad['chapters'][1]['start'] = 999
        errors = '\n'.join(multiply_content.check(bad, self.words))
        self.assertIn('number 300', errors)
        self.assertIn('evidence not found', errors)
        self.assertIn('chapter 2', errors)
        bad['approved_facts'] = ['300 jobs booked in 2025, per CRM export']
        self.assertNotIn('number 300', '\n'.join(multiply_content.check(bad, self.words)))

    def test_unapproved_plan_is_rejected_and_draft_uses_exact_words(self):
        self.assertIn('plan is not approved', multiply_content.check({**self.plan, 'approved': False}, self.words))
        draft = multiply_content.draft(self.words, min_chapter=3)
        self.assertFalse(draft['approved'])
        self.assertEqual(draft['chapters'][0]['start'], 0)
        self.assertEqual(len(draft['chapters']), 2)
        text = ' '.join(w['text'] for w in self.words)
        self.assertTrue(all(q['quote'] in text for q in draft['quote_candidates']))


class CreativePlans(unittest.TestCase):
    def setUp(self):
        self.clip = {'name': 'clip-001', 'props': {'video': 'clip.mp4', 'durationSeconds': 14, 'words': words(TALK), 'visuals': [], 'layout': 'full', 'focusX': 50}}

    def test_three_plans_differ_and_only_show_spoken_words(self):
        plans = creative_plans.make_plans([self.clip], speaker=['Jordan Lee', 'Owner'], sfx={'pop': 'sfx/pop.wav', 'impact': 'sfx/impact.wav'})
        self.assertEqual([p['variation'] for p in plans], ['educational', 'energy', 'premium'])
        self.assertTrue(all(p['approved'] is False for p in plans))
        edu, energy, premium = (p['props'] for p in plans)
        self.assertEqual((edu['layout'], energy['layout'], premium['captionStyle']), ('split', 'full', 'premium'))
        self.assertEqual(energy['hook']['text'], 'Speed to lead wins the job')
        self.assertTrue(energy['effects'] and energy['sfx'])
        self.assertEqual(premium['lowerThird']['name'], 'Jordan Lee')
        self.assertNotEqual(json.dumps(edu['visuals']), json.dumps(energy['visuals']))
        spoken = ' '.join(w['text'] for w in self.clip['props']['words'])
        for props in (edu, energy, premium):
            for v in props['visuals']:
                s = v['scene']
                for text in [s.get('quote'), *(s.get('items') or [])] + ([s.get('title')] if s.get('id') in ('full-screen', 'revenue-counter') else []):
                    if text and not text.replace(',', '').replace('$', '').isdigit():
                        self.assertIn(text.rstrip('.'), spoken)
                self.assertLessEqual(v['end'], 14)
                self.assertLess(v['start'], v['end'])
        metric = [v['scene'] for v in edu['visuals'] if v['scene'].get('id') == 'revenue-counter']
        self.assertEqual(metric[0]['metric'], 40)
        self.assertEqual(metric[0]['title'], 'We answered 40 calls in March')

    def test_jobs_only_for_approved_plans(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'in.json').write_text(json.dumps([self.clip]))
            run('scripts/creative_plans.py', 'plan', d / 'in.json', d / 'plans.json')
            data = json.loads((d / 'plans.json').read_text())
            data['plans'][1]['approved'] = True
            (d / 'plans.json').write_text(json.dumps(data))
            run('scripts/creative_plans.py', 'jobs', d / 'plans.json', d / 'jobs')
            jobs = json.loads((d / 'jobs' / 'jobs-001.json').read_text())
            self.assertEqual([j['name'] for j in jobs], ['clip-001-energy'])


class Performance(unittest.TestCase):
    def row(self, variation, views, likes, clip='c1', at='2026-01-01T00:00:00Z'):
        return performance.clean({'clip': clip, 'variation': variation, 'platform': 'Reels', 'views': views, 'likes': likes, 'recorded_at': at})

    def test_leader_needs_enough_views_and_a_real_gap(self):
        rep = performance.report([self.row('energy', 1000, 80), self.row('premium', 1000, 40)])
        self.assertEqual(rep['clips'][0]['leader'], 'energy')
        self.assertEqual(rep['clear_wins'], {'energy': 1})
        rep = performance.report([self.row('energy', 1000, 42), self.row('premium', 1000, 40)])
        self.assertIsNone(rep['clips'][0]['leader'])
        rep = performance.report([self.row('energy', 50, 20), self.row('premium', 1000, 40)])
        self.assertIn('Not enough views', rep['clips'][0]['result'])

    def test_latest_record_wins_and_bad_rows_fail(self):
        rows = [self.row('energy', 100, 5), self.row('energy', 900, 60, at='2026-01-03T00:00:00Z')]
        self.assertEqual(performance.latest(rows)[0]['views'], 900)
        with self.assertRaises(ValueError):
            performance.clean({'clip': 'c', 'variation': 'v', 'platform': 'p', 'views': -1})
        with self.assertRaises(ValueError):
            performance.clean({'variation': 'v', 'platform': 'p'})

    def test_cli_add_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = Path(d) / 'ledger.jsonl'
            for v, likes in (('energy', 90), ('premium', 30)):
                run('scripts/performance.py', 'add', ledger, '--clip', 'c1', '--variation', v, '--platform', 'reels', '--views', '1000', '--likes', str(likes))
            self.assertEqual(json.loads(run('scripts/performance.py', 'report', ledger).stdout)['clips'][0]['leader'], 'energy')


class Sounds(unittest.TestCase):
    def test_generate_and_validate(self):
        with tempfile.TemporaryDirectory() as d:
            manifest = sound_library.generate(d)
            self.assertEqual(len(manifest), 8)
            self.assertEqual(sound_library.validate(Path(d) / 'manifest.json', root=d), [])
            self.assertTrue(all(0.02 <= m['seconds'] <= 1.1 for m in manifest))
            bad = [{'id': 'x', 'path': 'pop.wav', 'license': 'CC-BY 4.0', 'source': 'site', 'approved': True}, {'id': 'y', 'path': '../escape.wav', 'license': 'CC0', 'source': 's', 'approved': True},
                   {'id': 'z', 'path': 'ding.wav', 'license': '', 'source': '', 'approved': False}]
            (Path(d) / 'bad.json').write_text(json.dumps(bad))
            errors = '\n'.join(sound_library.validate(Path(d) / 'bad.json', root=d))
            for expected in ('x: this license needs attribution', 'y: file missing or outside', 'z: name the license', 'z: not approved'):
                self.assertIn(expected, errors)


class Templates(unittest.TestCase):
    def make(self, d, **over):
        html = '<html><body><div data-composition-id="main"></div></body></html>'
        folder = Path(d) / 'tpl'
        folder.mkdir(exist_ok=True)
        (folder / 'index.html').write_text(over.pop('html', html))
        m = {'id': 'clean-title', 'name': 'Clean title', 'renderer': 'hyperframes', 'entry': 'index.html', 'source': 'local', 'license': 'MIT', 'reviewed': True,
             'files': [{'path': 'index.html', 'sha256': hashlib.sha256((folder / 'index.html').read_bytes()).hexdigest()}]}
        m.update(over)
        (folder / 'manifest.json').write_text(json.dumps(m))
        return folder

    def test_valid_templates_install(self):
        with tempfile.TemporaryDirectory() as d:
            m, errors = import_template.install(self.make(d), Path(d) / 'installed')
            self.assertEqual(errors, [])
            self.assertTrue((Path(d) / 'installed' / 'clean-title' / 'index.html').is_file())
            self.assertEqual(json.loads((Path(d) / 'installed' / 'registry.json').read_text())[0]['id'], 'clean-title')
        self.assertEqual(import_template.validate(ROOT / 'templates' / 'metric-reveal')[1], [])

    def test_unsafe_templates_are_refused(self):
        cases = {'license': ({'license': 'not yet selected'}, 'license must name'), 'review': ({'reviewed': False}, 'reviewed must be true'),
                 'hash': ({'files': [{'path': 'index.html', 'sha256': '0' * 64}]}, 'hash mismatch'), 'path': ({'files': [{'path': '../../etc/passwd', 'sha256': ''}], 'entry': '../../etc/passwd'}, 'outside the template'),
                 'scene': ({'renderer': 'remotion', 'composition': 'Scene-nope', 'files': []}, 'not a catalog scene'), 'id': ({'id': '../x'}, 'id must be')}
        for name, (over, expected) in cases.items():
            with tempfile.TemporaryDirectory() as d:
                self.assertIn(expected, '\n'.join(import_template.validate(self.make(d, **over))[1]), name)
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d, html='<script src="https://evil.example/x.js"></script>')
            self.assertIn('loads a script from the network', '\n'.join(import_template.validate(folder)[1]))


class Reference(unittest.TestCase):
    def test_normalize_marks_only_settled_same_format_posts_comparable(self):
        import datetime
        now = datetime.datetime(2026, 6, 30, tzinfo=datetime.timezone.utc)
        raw = [{'Post ID': 'a', 'Likes': '1,200', 'Comments': 30, 'Published At': '2026-06-01T10:00:00Z', 'Type': 'Carousel'},
               {'post_id': 'b', 'like_count': 10, 'comment_count': 1, 'date': '2026-06-28', 'type': 'carousel'},
               {'id': 'c', 'likes': 5, 'comments': 0, 'date': '2026-05-01', 'type': 'reel'}, {'id': 'a', 'likes': 1}, {'likes': 3}]
        rows = reference_import.normalize(raw, 'Creator', 'carousel', now=now)
        self.assertEqual([(r['id'], r['comparable']) for r in rows], [('a', True), ('b', False), ('c', False)])
        self.assertEqual(rows[0]['likes'], 1200)

    def test_fetch_sends_token_and_feeds_outlier_report(self):
        seen = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen['auth'] = self.headers.get('Authorization')
                body = json.dumps({'data': [{'id': str(i), 'likes': 100 if i else 900, 'comments': 5, 'date': '2020-01-01', 'type': 'reel'} for i in range(8)]}).encode()
                self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass

        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            import os
            os.environ['LVE_TEST_TOKEN'] = 'secret-token'
            rows = reference_import.normalize(reference_import.fetch(f'http://127.0.0.1:{server.server_port}/posts', 'LVE_TEST_TOKEN'), 'Creator', 'reel')
            self.assertEqual(seen['auth'], 'Bearer secret-token')
            with self.assertRaises(SystemExit):
                reference_import.fetch('http://example.com/posts')
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / 'rows.json').write_text(json.dumps(rows))
                top = json.loads(run('scripts/outlier_report.py', Path(d) / 'rows.json').stdout)[0]
                self.assertEqual((top['id'], top['peer_count']), ('0', 7))
                self.assertGreater(top['ratio'], 8)
        finally:
            server.shutdown(); server.server_close()

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg not installed')
    def test_style_profile_from_video(self):
        with tempfile.TemporaryDirectory() as d:
            make_video(Path(d) / 'ref.mp4', seconds=3, size='180x320')
            profile = reference_import.style_profile(Path(d) / 'ref.mp4')
            self.assertEqual(profile['frame']['orientation'], 'vertical')
            self.assertFalse(profile['verified'])
            self.assertTrue(profile['palette'] and abs(sum(c['share'] for c in profile['palette']) - 1) < 0.6)


if __name__ == '__main__':
    unittest.main()
