import http.client, json, os, sys, tempfile, threading, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python -m unittest tests.test_app` works as well as discover
from helpers import ROOT
import app

FAKE_RUN = r'''
import json, pathlib, sys, time
name = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--name='))
root = pathlib.Path.cwd()
(root / f'argv-{name}.json').write_text(json.dumps(sys.argv[1:]))
print(f'[{name}] Transcribing', flush=True)
for _ in range(400):
    if (root / f'go-{name}').exists():
        break
    time.sleep(0.025)
else:
    sys.exit(3)
if (root / f'fail-{name}').exists():
    sys.exit('Almost no speech was found in this recording.')
print(f'[{name}] Short 1 of 2: "Most owners lose the job"', flush=True)
print('a line from another tool', flush=True)
run = root / 'out' / 'runs' / name
(run / 'index.html').write_text('<main>review</main><footer><div></div></footer>')
print(f'[{name}] Done: 2 shorts, 3 quote cards, 5 posts planned.', flush=True)
print(f'[{name}] Open out/runs/{name}/index.html to review. Nothing has been posted.', flush=True)
print(f'[{name}] Note: Check the microphone before the next take.', flush=True)
'''
FAKE_TOOL = r'''
import pathlib, sys
with open(pathlib.Path.cwd() / 'calls.txt', 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\n')
if '--out' in sys.argv:
    pathlib.Path(sys.argv[sys.argv.index('--out') + 1]).write_text('<h1>Asset library</h1>')
print('short-01 (instagram): draft saved')
print('HighLevel refused the request (401) for tok-secret-123')
print('2 post(s) saved as drafts. Check them in the Social Planner.')
'''
ENV = {'HIGHLEVEL_TOKEN': 'tok-secret-123', 'HIGHLEVEL_LOCATION_ID': 'loc-9876', 'HIGHLEVEL_USER_ID': 'user-5432'}
POSTS = [
    {'id': 'short-01', 'kind': 'short', 'include': True, 'text': 'Speed to lead wins the work.', 'media': ['shorts/short-01-instagram.mp4'], 'platforms': ['instagram', 'tiktok'], 'when': '2031-01-07T12:15'},
    {'id': 'quote-01', 'kind': 'quote', 'include': True, 'text': 'Track every call.', 'media': ['cards/bold/quote-01.png'], 'platforms': ['instagram'], 'when': '2031-01-08T12:15'},
]


class AppCase(unittest.TestCase):
    environ = ENV

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = root = Path(self.tmp.name).resolve()
        (root / 'fake_run.py').write_text(FAKE_RUN)
        (root / 'fake_tool.py').write_text(FAKE_TOOL)
        (root / 'secret.txt').write_text('private')
        (root / 'public' / 'library').mkdir(parents=True)
        (root / 'public' / 'photo.png').write_bytes(b'png')
        (root / 'profiles').mkdir()
        (root / 'brand.config.json').write_text(json.dumps({'id': 'acme', 'name': 'Acme Roofing'}))
        (root / 'profiles' / 'acme.json').write_text(json.dumps({'id': 'acme', 'name': 'Acme Roofing', 'colors': {}}))
        (root / 'profiles' / 'other.json').write_text(json.dumps({'id': 'other', 'name': 'Other Co', 'colors': {}}))
        (root / 'profiles' / 'platforms.json').write_text(json.dumps({'instagram': {}}))
        tool = [sys.executable, str(root / 'fake_tool.py')]
        self.server, self.ws = app.serve(0, root, tools={'run': [sys.executable, str(root / 'fake_run.py')], 'send': tool, 'learn': tool, 'assets': tool}, environ=dict(self.environ))
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True).start()
        self.port = self.server.server_port

    def tearDown(self):
        self.ws.stop(); self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()

    def call(self, path, body=None, method=None, token=True, headers=None, raw=False):
        """One request. body: dict (JSON), bytes, or None. Returns (status, parsed body, headers)."""
        h = dict(headers or {})
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            h.setdefault('Content-Type', 'application/json')
        method = method or ('GET' if body is None else 'POST')
        if token and method == 'POST':
            h.setdefault('X-App-Token', self.ws.token)
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.putrequest(method, path, skip_host='Host' in h)
        if data is not None:
            h.setdefault('Content-Length', str(len(data)))
        for k, v in h.items():
            c.putheader(k, v)
        c.endheaders()
        if data and not raw:
            c.send(data)
        r = c.getresponse()
        out = r.read()
        c.close()
        return r.status, (json.loads(out) if 'json' in (r.getheader('Content-Type') or '') else out), r

    def add_video(self, name='talk.mp4', data=b'video-bytes'):
        status, d, _ = self.call('/api/upload', data, headers={'X-File-Name': name, 'Content-Type': 'application/octet-stream'})
        self.assertEqual(status, 201, d)
        return d['file']

    def make_run(self, name='demo', approved=False):
        run = self.root / 'out' / 'runs' / name
        (run / 'shorts').mkdir(parents=True)
        (run / 'work').mkdir()
        (run / 'shorts' / 'short-01-instagram.mp4').write_bytes(b'0123456789')
        (run / 'work' / 'notes.py').write_text('x = 1')
        (run / 'index.html').write_text('<main>review page</main><footer><div></div></footer>')
        (run / 'schedule.json').write_text(json.dumps({'approved': approved, 'timezone': 'America/New_York', 'posts': POSTS}))
        return run

    def wait(self, test, what='condition'):
        for _ in range(240):
            got = test()
            if got:
                return got
            time.sleep(0.025)
        self.fail(f'Timed out waiting for {what}')

    def job(self, name):
        return next((j for j in self.call('/api/state')[1]['jobs'] if j['name'] == name), None)

    def task(self, task_id):
        return self.wait(lambda: (lambda t: t if t['state'] != 'running' else None)(self.call('/api/tasks/' + task_id)[1]), 'send to finish')

    def calls(self):
        f = self.root / 'calls.txt'
        return f.read_text().splitlines() if f.exists() else []


class Safety(AppCase):
    def test_every_post_needs_the_page_token(self):
        for path in ('/api/start', '/api/upload', '/api/runs/demo/schedule', '/api/runs/demo/send', '/api/report', '/api/library'):
            self.assertEqual(self.call(path, {}, token=False)[0], 403, path)
            self.assertEqual(self.call(path, {}, token=False, headers={'X-App-Token': 'wrong'})[0], 403, path)
        self.assertEqual(self.call('/api/start', {}, token=False, headers={'X-App-Token': 'né'.encode().decode('latin-1')})[0], 403)

    def test_cross_origin_and_foreign_host_posts_are_refused(self):
        self.make_run(approved=True)
        body = {'mode': 'drafts'}
        self.assertEqual(self.call('/api/runs/demo/send', body, headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.call('/api/runs/demo/send', body, headers={'Origin': f'http://localhost:{self.port}'})[0], 403)  # not the host it was sent to
        self.assertEqual(self.call('/api/runs/demo/send', body, headers={'Sec-Fetch-Site': 'cross-site'})[0], 403)
        self.assertEqual(self.call('/api/runs/demo/send', body, headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.call('/api/state', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.calls(), [])
        status, d, _ = self.call('/api/runs/demo/send', body, headers={'Origin': f'http://127.0.0.1:{self.port}', 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(status, 202)
        self.task(d['task'])

    def test_page_carries_the_token_and_never_names_the_planner(self):
        status, page, r = self.call('/')
        text = page.decode()
        self.assertEqual(status, 200)
        self.assertIn(self.ws.token, text)
        self.assertNotIn('__TOKEN__', text)
        self.assertNotIn('highlevel', text.lower())
        self.assertNotIn('http://', text.replace('http://127.0.0.1', ''))
        self.assertNotIn('https://', text)  # no outside requests
        self.assertEqual(r.getheader('X-Frame-Options'), 'DENY')
        self.assertNotIn('tok-secret-123', json.dumps(self.call('/api/state')[1]))

    def test_only_files_inside_a_run_or_public_are_served(self):
        run = self.make_run()
        os.symlink(self.root / 'secret.txt', run / 'link.txt')
        self.assertEqual(self.call('/runs/demo/shorts/short-01-instagram.mp4')[1], b'0123456789')
        status, part, r = self.call('/runs/demo/shorts/short-01-instagram.mp4', headers={'Range': 'bytes=2-4'})
        self.assertEqual((status, part), (206, b'234'))
        self.assertEqual(self.call('/public/photo.png')[1], b'png')
        for path in ('/runs/demo/../../../secret.txt', '/runs/demo/%2e%2e/%2e%2e/%2e%2e/secret.txt', '/runs/demo/..%2f..%2f..%2fsecret.txt', '/runs/demo/shorts/../../../../secret.txt',
                     '/runs/../../secret.txt', '/runs/%2e%2e/secret.txt', '/runs/demo/link.txt', '/runs/demo/work/notes.py', '/runs/nope/index.html',
                     '/public/../secret.txt', '/public/%2e%2e/secret.txt', '/public/library/library.json', '/out/../secret.txt', '/out/runs/demo/schedule.json',
                     '/secret.txt', '/scripts/app.py', '/brand.config.json', '//etc/passwd', '/runs/demo//etc/passwd'):
            status, body, _ = self.call(path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b'private', body if isinstance(body, bytes) else json.dumps(body).encode(), path)

    def test_review_page_is_served_with_the_save_button_wired_to_the_app(self):
        self.make_run()
        status, _, r = self.call('/runs/demo')
        self.assertEqual((status, r.getheader('Location')), (302, '/runs/demo/'))
        page = self.call('/runs/demo/')[1].decode()
        self.assertIn('review page', page)
        self.assertIn('/api/runs/demo/schedule', page)
        self.assertIn(self.ws.token, page)
        self.assertNotIn('highlevel', page.lower())


class Uploads(AppCase):
    def test_upload_is_streamed_to_disk_with_a_safe_name(self):
        big = os.urandom(3 * 1024 * 1024 + 17)  # more than one piece
        stored = self.add_video('../../My Talk (final)!.MOV', big)
        self.assertEqual(stored, 'My-Talk-final.mov')
        saved = self.root / 'out' / 'uploads' / stored
        self.assertEqual(saved.read_bytes(), big)
        self.assertEqual(self.add_video('C:\\clips\\My Talk (final)!.MOV', b'x'), 'My-Talk-final-2.mov')
        self.assertEqual(self.add_video('%2e%2e%2fetc%2fpasswd.mp4', b'x'), 'passwd.mp4')
        self.assertEqual(sorted(f.name for f in (self.root / 'out' / 'uploads').iterdir()), ['My-Talk-final-2.mov', 'My-Talk-final.mov', 'passwd.mp4'])
        self.assertFalse((self.root / 'etc').exists())
        self.assertEqual(sorted(u['file'] for u in self.call('/api/state')[1]['uploads']), ['My-Talk-final-2.mov', 'My-Talk-final.mov', 'passwd.mp4'])

    def test_upload_reads_in_pieces_not_all_at_once(self):
        sizes = []

        class Spy:
            def __init__(self, f):
                self.f = f
            def read(self, n=-1):
                sizes.append(n)
                return self.f.read(n)
            def __getattr__(self, k):
                return getattr(self.f, k)
        handler = self.server.RequestHandlerClass
        real = handler.setup
        def setup(h):
            real(h)
            h.rfile = Spy(h.rfile)
        handler.setup = setup
        try:
            self.add_video('talk.mp4', os.urandom(2 * 1024 * 1024 + 5))
        finally:
            handler.setup = real
        self.assertGreaterEqual(len(sizes), 3)
        self.assertLessEqual(max(sizes), 1024 * 1024)

    def test_upload_refuses_wrong_types_and_oversize_before_reading(self):
        for name in ('notes.txt', 'run.py', 'video.mp4.exe', 'noext', ''):
            status, d, _ = self.call('/api/upload', b'data', headers={'X-File-Name': name})
            self.assertEqual(status, 400, name)
        status, d, _ = self.call('/api/upload', b'', headers={'X-File-Name': 'big.mp4', 'Content-Length': str(4 * 1024 ** 3 + 1)}, raw=True, method='POST')
        self.assertEqual(status, 413)
        self.assertIn('4 GB', d['error'])
        self.assertEqual(self.call('/api/upload', b'', headers={'X-File-Name': 'empty.mp4', 'Content-Length': '0'}, method='POST')[0], 400)
        uploads = self.root / 'out' / 'uploads'
        self.assertEqual(list(uploads.iterdir()) if uploads.exists() else [], [])

    def test_a_cut_off_upload_leaves_nothing_behind(self):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.putrequest('POST', '/api/upload')
        for k, v in {'X-App-Token': self.ws.token, 'X-File-Name': 'cut.mp4', 'Content-Length': '5000'}.items():
            c.putheader(k, v)
        c.endheaders()
        c.send(b'only some')
        c.sock.shutdown(1)
        self.assertEqual(c.getresponse().status, 400)
        c.close()
        self.assertEqual(list((self.root / 'out' / 'uploads').iterdir()), [])


class Runs(AppCase):
    def start(self, **over):
        return self.call('/api/start', {'file': self.video, 'speaker': 'Jo Smith', 'shorts': 2, 'style': 'split', 'look': 'notes', 'times': ['18:30', '12:15'], 'timezone': 'America/Chicago', **over})

    def setUp(self):
        super().setUp()
        self.video = self.add_video()

    def test_one_run_at_a_time_with_steps_read_from_the_log(self):
        status, first, _ = self.start(name='First Talk')
        self.assertEqual((status, first['name'], first['ahead']), (202, 'first-talk', 0))
        status, second, _ = self.start(name='second')
        self.assertEqual((status, second['ahead']), (202, 1))
        self.assertEqual(self.start(name='second')[0], 409)  # same name while it waits
        a = self.wait(lambda: (lambda j: j if j['step'] else None)(self.job('first-talk')), 'first step')
        self.assertEqual((a['state'], a['step']), ('running', 'Transcribing'))
        self.assertEqual([s['state'] for s in a['steps']], ['current', 'waiting', 'waiting', 'waiting', 'waiting', 'waiting'])
        time.sleep(0.2)
        self.assertEqual(self.job('second')['state'], 'queued')
        self.assertFalse((self.root / 'argv-second.json').exists())  # the second has not been started
        runs = {r['name']: r['state'] for r in self.call('/api/state')[1]['runs']}
        self.assertEqual(runs['first-talk'], 'running')
        (self.root / 'go-first-talk').touch()
        a = self.wait(lambda: (lambda j: j if j['state'] == 'done' else None)(self.job('first-talk')), 'first run to finish')
        self.assertEqual([s['state'] for s in a['steps']], ['done', 'skipped', 'done', 'skipped', 'skipped', 'done'])
        self.assertEqual(a['notes'], ['Open out/runs/first-talk/index.html to review. Nothing has been posted.', 'Check the microphone before the next take.'])
        b = self.wait(lambda: (lambda j: j if j['state'] == 'running' and j['step'] else None)(self.job('second')), 'second run to start')
        self.assertEqual(b['step'], 'Transcribing')
        (self.root / 'go-second').touch()
        self.wait(lambda: self.job('second')['state'] == 'done', 'second run to finish')
        argv = json.loads((self.root / 'argv-first-talk.json').read_text())
        self.assertEqual(argv, [str(self.root / 'out' / 'uploads' / 'talk.mp4'), '--name=first-talk', '--speaker=Jo Smith', '--shorts', '2', '--style', 'split', '--template', 'notes',
                                '--times', '12:15', '18:30', '--timezone=America/Chicago'])
        log = (self.root / 'out' / 'runs' / 'first-talk' / 'app.log').read_text()
        self.assertIn('[first-talk] Done: 2 shorts', log)
        self.assertIn('a line from another tool', log)

    def test_let_my_results_decide_leaves_the_choice_to_the_runner(self):
        self.start(name='auto', style='auto', look='auto', times=[], start='', shorts=0, speaker='--skip cuts; rm -rf /')
        self.wait(lambda: (self.root / 'argv-auto.json').exists(), 'run to start')
        argv = json.loads((self.root / 'argv-auto.json').read_text())
        self.assertEqual(argv[1:], ['--name=auto', '--speaker=--skip cuts; rm -rf /', '--shorts', '0', '--timezone=America/Chicago'])  # one argument, never a shell string
        (self.root / 'go-auto').touch()

    def test_a_failed_run_says_why(self):
        (self.root / 'fail-bad').touch(); (self.root / 'go-bad').touch()
        self.start(name='bad')
        j = self.wait(lambda: (lambda j: j if j['state'] == 'failed' else None)(self.job('bad')), 'run to fail')
        self.assertIn('Almost no speech was found', j['problem'])

    def test_a_run_can_be_stopped(self):
        _, j, _ = self.start(name='long')
        _, waiting, _ = self.start(name='later')
        self.wait(lambda: self.job('long')['step'], 'run to start')
        self.assertEqual(self.call(f'/api/jobs/{waiting["id"]}/cancel', {})[0], 200)
        self.assertEqual(self.call(f'/api/jobs/{j["id"]}/cancel', {})[0], 200)
        self.wait(lambda: self.job('long')['state'] == 'stopped', 'run to stop')
        time.sleep(0.2)
        self.assertEqual(self.job('later')['state'], 'stopped')
        self.assertFalse((self.root / 'argv-later.json').exists())
        self.assertEqual(self.call(f'/api/jobs/{j["id"]}/cancel', {})[0], 404)

    def test_start_checks_every_field(self):
        for bad in ({'file': '../../secret.txt'}, {'file': '../uploads/talk.mp4'}, {'file': 'missing.mp4'}, {'file': ''}, {'shorts': 7}, {'shorts': -1}, {'shorts': 'many'},
                    {'style': 'sideways'}, {'look': 'neon'}, {'start': '2020-01-01'}, {'start': 'tomorrow'}, {'times': ['25:00']}, {'times': ['12:15; rm']}, {'times': '12:15'},
                    {'timezone': 'Mars/Olympus'}, {'timezone': '../../etc/passwd'}):
            status, d, _ = self.start(**bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(d['error'])
        self.assertEqual(self.call('/api/state')[1]['jobs'], [])

    def test_state_lists_looks_brand_and_runs(self):
        self.make_run('older', approved=True)
        (self.root / 'out' / 'runs' / 'older' / 'social-drafts.json').write_text(json.dumps({'uploads': {}, 'abc': {'post': 'short-01', 'status': 'draft'}}))
        (self.root / 'out' / 'runs' / 'empty').mkdir()
        s = self.call('/api/state')[1]
        self.assertEqual(s['looks'], app.FALLBACK_LOOKS)  # the stand-in runner has no LOOKS, so the built-in list is used
        self.assertEqual(s['brand'], {'name': 'Acme Roofing', 'profiles': [{'file': 'acme.json', 'name': 'Acme Roofing', 'active': True}, {'file': 'other.json', 'name': 'Other Co', 'active': False}]})
        runs = {r['name']: r for r in s['runs']}
        self.assertEqual({k: runs['older'][k] for k in ('approved', 'shorts', 'cards', 'posts', 'sent', 'review', 'path', 'state')},
                         {'approved': True, 'shorts': 1, 'cards': 1, 'posts': 2, 'sent': 1, 'review': True, 'path': 'out/runs/older', 'state': 'done'})
        self.assertEqual((runs['empty']['approved'], runs['empty']['review'], runs['empty']['state']), (None, False, 'stopped'))
        self.assertEqual(s['planner']['missing'], [])

    def test_looks_come_from_run_py(self):
        import ast
        src = (ROOT / 'scripts' / 'run.py').read_text()
        real = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'LOOKS')
        self.assertEqual(app.looks(), real)
        self.assertEqual(app.looks(self.root / 'nope.py'), app.FALLBACK_LOOKS)

    def test_progress_reads_only_this_runs_lines(self):
        text = '[other] Done: 1 shorts\n[demo] Transcribing\n[demo] Removing 4 mistakes and pauses (12s)\n[demo] Transcribing the edit\n[demo] Short 2 of 3: "x"\nnoise\n[demo] Note: mic\n'
        steps, current, notes = app.progress('demo', text)
        self.assertEqual([s['state'] for s in steps], ['done', 'done', 'current', 'waiting', 'waiting', 'waiting'])
        self.assertEqual((current, notes), ('Short 2 of 3: "x"', ['mic']))
        steps, current, _ = app.progress('demo', '[demo] Quote cards and carousel\n')
        self.assertEqual([s['state'] for s in steps], ['skipped', 'skipped', 'skipped', 'skipped', 'current', 'waiting'])
        self.assertEqual([s['state'] for s in app.progress('demo', '')[0]], ['waiting'] * 6)


class Approve(AppCase):
    def save(self, schedule, name='demo'):
        return self.call(f'/api/runs/{name}/schedule', schedule)

    def test_saving_keeps_the_previous_schedule(self):
        run = self.make_run()
        before = (run / 'schedule.json').read_text()
        edited = [dict(POSTS[0], text='New words.', when='2031-02-01T09:00', platforms=['facebook']), dict(POSTS[1], include=False)]
        status, d, _ = self.save({'approved': True, 'timezone': 'Asia/Tokyo', 'posts': edited})
        self.assertEqual((status, d), (200, {'saved': True, 'approved': True, 'posts': 2}))
        saved = json.loads((run / 'schedule.json').read_text())
        self.assertEqual((saved['approved'], saved['posts'][0]['text'], saved['posts'][1]['include']), (True, 'New words.', False))
        self.assertEqual(saved['timezone'], 'America/New_York')  # the run's own timezone stays
        self.assertEqual((run / 'schedule.prev.json').read_text(), before)
        self.assertTrue(next(r for r in self.call('/api/state')[1]['runs'] if r['name'] == 'demo')['approved'])

    def test_a_schedule_that_does_not_match_the_run_is_refused(self):
        run = self.make_run()
        before = (run / 'schedule.json').read_text()
        bad = [
            {'approved': 'yes', 'posts': POSTS}, {'approved': 1, 'posts': POSTS}, {'posts': POSTS}, {'approved': True}, {'approved': True, 'posts': 'all'}, [],
            {'approved': True, 'posts': POSTS[:1]},
            {'approved': True, 'posts': POSTS + [dict(POSTS[0], id='short-99')]},
            {'approved': True, 'posts': [dict(POSTS[0], id='short-02'), POSTS[1]]},
            {'approved': True, 'posts': [POSTS[0], POSTS[0]]},
            {'approved': True, 'posts': [dict(POSTS[0], media=['../../../secret.txt']), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], media=['/etc/passwd']), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], platforms=['myspace']), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], when='soon'), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], when='2031-13-45T12:15'), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], text=None), POSTS[1]]},
            {'approved': True, 'posts': [dict(POSTS[0], include='no'), POSTS[1]]},
        ]
        for schedule in bad:
            status, d, _ = self.save(schedule)
            self.assertEqual(status, 400, schedule)
        self.assertEqual(self.call('/api/runs/demo/schedule', b'{not json')[0], 400)
        self.assertEqual(self.save({'approved': True, 'posts': POSTS}, 'nope')[0], 404)
        self.assertEqual(self.save({'approved': True, 'posts': POSTS}, '..')[0], 404)
        self.assertEqual((run / 'schedule.json').read_text(), before)
        self.assertFalse((run / 'schedule.prev.json').exists())


class Send(AppCase):
    def send(self, body, name='demo'):
        return self.call(f'/api/runs/{name}/send', body)

    def test_nothing_is_sent_until_the_schedule_is_approved(self):
        self.make_run(approved=False)
        for body in ({'mode': 'drafts'}, {'mode': 'schedule', 'confirm': 'SCHEDULE'}):
            status, d, _ = self.send(body)
            self.assertEqual(status, 409, body)
            self.assertIn('not approved', d['error'])
        (self.root / 'out' / 'runs' / 'demo' / 'schedule.json').write_text(json.dumps({'approved': 'true', 'posts': POSTS}))  # the word, not the value
        self.assertEqual(self.send({'mode': 'drafts'})[0], 409)
        self.assertEqual(self.send({'mode': 'publish'})[0], 400)
        self.assertEqual(self.calls(), [])

    def test_scheduling_needs_the_typed_word(self):
        run = self.make_run(approved=True)
        for body in ({'mode': 'schedule'}, {'mode': 'schedule', 'confirm': 'schedule'}, {'mode': 'schedule', 'confirm': 'yes'}, {'mode': 'schedule', 'confirm': ' SCHEDULE'}, {'mode': 'schedule', 'confirm': True}):
            status, d, _ = self.send(body)
            self.assertEqual(status, 400, body)
            self.assertIn('SCHEDULE', d['error'])
        self.assertEqual(self.calls(), [])
        status, d, _ = self.send({'mode': 'schedule', 'confirm': 'SCHEDULE'})
        self.assertEqual(status, 202)
        t = self.task(d['task'])
        self.assertEqual(self.calls(), [f'plan {run / "schedule.json"} --send --schedule'])
        self.assertEqual(t['state'], 'done')

    def test_drafts_show_the_tools_lines_without_secrets_or_the_planners_name(self):
        run = self.make_run(approved=True)
        status, d, _ = self.send({'mode': 'drafts'})
        self.assertEqual(status, 202)
        t = self.task(d['task'])
        self.assertEqual(self.calls(), [f'plan {run / "schedule.json"} --send'])
        self.assertEqual(t['lines'], ['No social accounts have been chosen on this computer yet, so every post will be skipped.', 'Short-01 (instagram): draft saved',
                                      'Your social planner refused the request (401) for [hidden]', '2 post(s) saved as drafts. Check them in your social planner.'])

    def test_preview_sends_nothing(self):
        run = self.make_run(approved=False)
        status, d, _ = self.send({'mode': 'preview'})
        self.assertEqual(status, 202)
        self.task(d['task'])
        self.assertEqual(self.calls(), [f'plan {run / "schedule.json"}'])


class SendWithoutSettings(AppCase):
    environ = {'HIGHLEVEL_TOKEN': 'tok-secret-123', 'HIGHLEVEL_LOCATION_ID': '  '}

    def test_missing_settings_are_named_and_nothing_is_sent(self):
        self.make_run(approved=True)
        for body in ({'mode': 'drafts'}, {'mode': 'schedule', 'confirm': 'SCHEDULE'}):
            status, d, _ = self.call('/api/runs/demo/send', body)
            self.assertEqual(status, 412, body)
            self.assertEqual(d['missing'], ['HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID'])
            self.assertIn('HIGHLEVEL_LOCATION_ID, HIGHLEVEL_USER_ID', d['error'])
            self.assertIn('Nothing was sent', d['error'])
            self.assertNotIn('tok-secret-123', json.dumps(d))
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.call('/api/state')[1]['planner']['missing'], ['HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID'])


class ResultsAndLibrary(AppCase):
    def test_results_file_goes_to_the_learner(self):
        run = self.make_run()
        csv = b'Title,Views\nSpeed to lead wins the work.,1800\n'
        status, d, _ = self.call('/api/runs/demo/results?platform=instagram', csv, headers={'Content-Type': 'text/csv'})
        self.assertEqual(status, 200)
        saved = list((self.root / 'out' / 'uploads' / 'results').iterdir())
        self.assertEqual((len(saved), saved[0].read_bytes()), (1, csv))
        self.assertEqual(self.calls(), [f'log {run}', f'import {saved[0]} --platform instagram'])
        self.assertTrue(d['ok'])
        self.assertEqual(self.call('/api/runs/demo/results?platform=--help', csv)[0], 400)
        self.assertEqual(self.call('/api/runs/demo/results?platform=instagram', b'  ')[0], 400)
        self.assertEqual(self.call('/api/runs/nope/results?platform=instagram', csv)[0], 404)
        status, d, _ = self.call('/api/report', {})
        self.assertEqual((status, self.calls()[-1]), (200, 'report'))
        self.assertNotIn('HighLevel', '\n'.join(d['lines']))

    def test_library_page_is_built_only_when_a_library_exists(self):
        self.assertEqual(self.call('/api/library', {})[0], 404)
        self.assertFalse(self.call('/api/state')[1]['library'])
        (self.root / 'public' / 'library' / 'library.json').write_text('[]')
        status, d, _ = self.call('/api/library', {})
        self.assertEqual((status, d), (200, {'url': '/out/library.html'}))
        self.assertEqual(self.calls(), [f'sheet --out {self.root / "out" / "library.html"}'])
        self.assertIn(b'Asset library', self.call('/out/library.html')[1])


if __name__ == '__main__':
    unittest.main()
