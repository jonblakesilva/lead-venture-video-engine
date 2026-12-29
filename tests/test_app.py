import contextlib, http.client, io, json, os, sys, tempfile, threading, time, unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python -m unittest tests.test_app` works as well as discover
from helpers import ROOT
import app, connection, social_drafts
from test_connection import KEY, FakeKeyring, isolate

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
import json, os, pathlib, sys
with open(pathlib.Path.cwd() / 'calls.txt', 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\n')
(pathlib.Path.cwd() / 'given-env.json').write_text(json.dumps({k: v for k, v in os.environ.items() if k.startswith('HIGHLEVEL_')}))
if sys.argv[1:3] == ['accounts', '--json']:
    listing = pathlib.Path.cwd() / 'accounts.json'
    if not listing.exists():
        sys.exit('HighLevel refused the request (401): bad token ' + os.environ.get('HIGHLEVEL_TOKEN', 'no token given'))
    print(listing.read_text())
    sys.exit(0)
if (pathlib.Path.cwd() / 'plan.txt').exists() and sys.argv[1] == 'plan' and '--send' not in sys.argv:
    print((pathlib.Path.cwd() / 'plan.txt').read_text(), end='')
    sys.exit(0)
if '--out' in sys.argv:
    pathlib.Path(sys.argv[sys.argv.index('--out') + 1]).write_text('<h1>Asset library</h1>')
print('short-01 (instagram): draft saved')
print('HighLevel refused the request (401) for ' + os.environ.get('HIGHLEVEL_TOKEN', 'no token given'))
print('2 post(s) saved as drafts. Check them in the Social Planner.')
'''
ENV = {'HIGHLEVEL_TOKEN': 'tok-secret-123', 'HIGHLEVEL_LOCATION_ID': 'loc-9876', 'HIGHLEVEL_USER_ID': 'user-5432'}
FOUND = [
    {'platform': 'instagram', 'name': 'acmeroofing', 'id': 'ig-111'}, {'platform': 'instagram', 'name': 'acme_second', 'id': 'ig-222'},
    {'platform': 'facebook', 'name': 'Acme Roofing', 'id': 'fb-333'}, {'platform': 'threads', 'name': 'acme', 'id': 'th-444'},
    {'platform': 'Bad Platform!', 'name': 'x', 'id': 'zz'}, {'platform': 'tiktok', 'name': 'no id'}, 'junk',
]
POSTS = [
    {'id': 'short-01', 'kind': 'short', 'include': True, 'text': 'Speed to lead wins the work.', 'media': ['shorts/short-01-instagram.mp4'], 'platforms': ['instagram', 'tiktok'], 'when': '2031-01-07T12:15'},
    {'id': 'quote-01', 'kind': 'quote', 'include': True, 'text': 'Track every call.', 'media': ['cards/bold/quote-01.png'], 'platforms': ['instagram'], 'when': '2031-01-08T12:15'},
]


class AppCase(unittest.TestCase):
    environ = ENV

    keyring = None  # `import keyring` fails, so a saved key goes to the private file

    def setUp(self):
        self.config = isolate(self, self.keyring)  # never this computer's real connection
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
        for path in ('/api/start', '/api/upload', '/api/runs/demo/schedule', '/api/runs/demo/send', '/api/report', '/api/library', '/api/accounts/find', '/api/accounts'):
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

    def test_also_make_choices_become_flags(self):
        _, d, _ = self.start(name='more', shapes=['wide', 'feed'], variations=3, overlays='basic')
        self.assertEqual(d['options']['shapes'], ['feed', 'wide'])
        self.assertEqual((d['options']['variations'], d['options']['overlays']), (3, 'basic'))
        self.wait(lambda: (self.root / 'argv-more.json').exists(), 'run to start')
        argv = json.loads((self.root / 'argv-more.json').read_text())
        self.assertEqual(argv[1:], ['--name=more', '--speaker=Jo Smith', '--shorts', '2', '--style', 'split', '--shapes', 'feed', 'wide', '--variations', '3', '--overlays', 'basic',
                                    '--template', 'notes', '--times', '12:15', '18:30', '--timezone=America/Chicago'])
        (self.root / 'go-more').touch()
        # Every flag the page can add is one the runner knows.
        import run as runner
        a = runner.parser().parse_args(argv)
        self.assertEqual((a.shapes, a.variations, a.overlays), (['feed', 'wide'], 3, 'basic'))
        # Nothing ticked: no new flag at all, so a plain run is what it always was.
        self.start(name='plain', shapes=[], variations=1, overlays='auto')
        self.wait(lambda: (self.root / 'argv-plain.json').exists(), 'run to start')
        plain = json.loads((self.root / 'argv-plain.json').read_text())
        self.assertFalse({'--shapes', '--variations', '--overlays'} & set(plain))
        (self.root / 'go-plain').touch()
        self.start(name='none', overlays='off', shapes=['square'])
        self.wait(lambda: (self.root / 'argv-none.json').exists(), 'run to start')
        self.assertIn(' --shapes square --overlays off ', ' '.join(json.loads((self.root / 'argv-none.json').read_text())))
        (self.root / 'go-none').touch()
        for bad in ({'shapes': ['round']}, {'shapes': 'feed'}, {'shapes': ['feed', '--skip']}, {'shapes': [3]}, {'variations': 2}, {'variations': '3'}, {'variations': True}, {'overlays': 'lots'}, {'overlays': '--no-learn'}):
            status, d, _ = self.start(name='bad', **bad)
            self.assertEqual(status, 400, bad)

    def test_page_offers_the_extra_shapes_styles_and_graphics(self):
        text = self.call('/')[1].decode()
        for words in ('Also make', '4:5 for the feed', 'Square', 'Widescreen (widescreen footage only)', 'Make 3 styles of each short (takes about 3 times longer)',
                      'Floating graphics', 'From what I say', 'Numbers only', '>None<', 'times longer'):
            self.assertIn(words, text)
        self.assertNotIn('highlevel', text.lower())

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

    def test_shapes_and_styles_can_be_chosen_but_files_cannot_be_changed(self):
        run = self.make_run()
        files = {'vertical': 'shorts/short-01-energy-instagram.mp4', 'feed': 'shorts/short-01-energy-feed.mp4'}
        three = [{'id': f'short-01-{v}', 'kind': 'short', 'include': v == 'energy', 'alternate': v != 'energy', 'variant': v, 'group': 'short-01', 'text': 'Speed to lead wins the work.',
                  'media': [f'shorts/short-01-{v}-instagram.mp4'], 'files': files if v == 'energy' else {'vertical': f'shorts/short-01-{v}-instagram.mp4'}, 'platforms': ['instagram', 'facebook'], 'when': '2031-01-07T12:15'}
                 for v in ('energy', 'educational', 'premium')]
        (run / 'schedule.json').write_text(json.dumps({'approved': False, 'timezone': 'America/New_York', 'posts': three + [POSTS[1]]}))
        listed = next(r for r in self.call('/api/state')[1]['runs'] if r['name'] == 'demo')
        self.assertEqual((listed['shorts'], listed['posts']), (1, 2), 'styles kept back are not counted as posts')
        # What the review page does when another style is picked, and when all three are posted: only include, alternate and dates move.
        switched = [dict(three[0], include=False, alternate=True), three[1], dict(three[2], include=True, alternate=False), POSTS[1]]
        self.assertEqual(self.save({'approved': False, 'posts': switched})[0], 200)
        every = [dict(three[0], include=True, when='2031-01-09T12:15'), dict(three[1], include=True, when='2031-01-10T12:15'), dict(three[2], include=True), POSTS[1]]
        status, d, _ = self.save({'approved': True, 'posts': every})
        self.assertEqual((status, d['posts']), (200, 4))
        self.assertEqual(json.loads((run / 'schedule.json').read_text())['posts'][0]['files'], files)
        self.assertEqual(next(r for r in self.call('/api/state')[1]['runs'] if r['name'] == 'demo')['shorts'], 3)
        before = (run / 'schedule.json').read_text()
        for change in ({'files': {**files, 'feed': '../../../secret.txt'}}, {'files': {**files, 'wide': 'shorts/short-01-energy-wide.mp4'}}, {'files': {'vertical': files['vertical']}}, {'files': None},
                       {'media': three[1]['media']}, {'variant': 'premium'}, {'group': 'short-02'}, {'alternate': 'no'}):
            status, d, _ = self.save({'approved': True, 'posts': [dict(every[0], **change), *every[1:]]})
            self.assertEqual(status, 400, change)
        self.assertEqual(self.save({'approved': True, 'posts': [dict(every[2], files=files), every[0], every[1], POSTS[1]]})[0], 400, 'one style cannot borrow the files of another')
        self.assertEqual((run / 'schedule.json').read_text(), before)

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


class Closing(AppCase):
    def test_closing_waits_for_a_send_so_nothing_is_written_afterwards(self):
        # A send left going used to write its notes into a folder that was already being removed.
        self.make_run(approved=True)
        slow = self.root / 'slow_tool.py'
        slow.write_text("import pathlib, time\ntime.sleep(0.6)\n(pathlib.Path.cwd() / 'late.txt').write_text('done')\nprint('short-01 (instagram): draft saved')\n")
        self.ws.tools['send'] = [sys.executable, str(slow)]
        (self.root / 'social.accounts.json').write_text(json.dumps({'instagram': 'ig-111'}))
        status, d, _ = self.call('/api/runs/demo/send', {'mode': 'drafts'})
        self.assertEqual(status, 202, d)
        self.ws.stop()
        self.assertFalse(any(t.is_alive() for t in self.ws.senders))
        self.assertFalse(self.ws.worker.is_alive())
        self.assertTrue((self.root / 'late.txt').exists())
        self.assertEqual(self.ws.tasks[d['task']]['state'], 'done')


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


class WherePostsGo(AppCase):
    def listed(self):
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        status, d, _ = self.call('/api/accounts/find', {})
        self.assertEqual(status, 200, d)
        return d

    def test_listing_needs_the_page_token_and_this_page(self):
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        self.assertEqual(self.call('/api/accounts/find', {}, token=False)[0], 403)
        self.assertEqual(self.call('/api/accounts/find', {}, token=False, headers={'X-App-Token': 'wrong'})[0], 403)
        self.assertEqual(self.call('/api/accounts/find', {}, headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.call('/api/accounts/find', {}, headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.call('/api/accounts', {'accounts': {'instagram': 'ig-111'}}, token=False)[0], 403)
        self.assertEqual(self.call('/api/accounts/find', method='GET')[0], 404)  # never on a plain page load
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.root / 'social.accounts.json').exists())

    def test_listing_returns_names_and_ids_and_is_kept_for_the_next_start(self):
        d = self.listed()
        self.assertEqual(self.calls(), ['accounts --json'])
        self.assertEqual(d['found'], FOUND[:4])  # the broken rows are dropped
        self.assertEqual(d['platforms'], ['instagram', 'facebook', 'tiktok', 'youtube', 'linkedin', 'google', 'pinterest', 'threads'])
        self.assertEqual(d['chosen'], {})
        self.assertNotIn('tok-secret-123', json.dumps(d))
        self.assertEqual(self.call('/api/state')[1]['planner']['found'], FOUND[:4])
        fresh = app.Workspace(self.root, environ=dict(ENV))  # the app started again: names come from the kept copy, nothing is called
        try:
            self.assertEqual(fresh.where()['found'], FOUND[:4])
        finally:
            fresh.stop()
        self.assertEqual(self.calls(), ['accounts --json'])

    def test_a_refused_listing_says_so_without_the_token_or_the_planners_name(self):
        status, d, _ = self.call('/api/accounts/find', {})
        self.assertEqual(status, 502)
        self.assertEqual(d['error'], 'Your accounts could not be listed. Your social planner refused the request (401): bad token [hidden]')
        (self.root / 'accounts.json').write_text('not json')
        self.assertEqual(self.call('/api/accounts/find', {})[0], 502)
        self.assertEqual(self.call('/api/state')[1]['planner']['found'], [])

    def test_save_writes_the_file_the_command_line_writes(self):
        self.listed()
        status, d, _ = self.call('/api/accounts', {'accounts': {'instagram': 'ig-222', 'facebook': 'fb-333', 'tiktok': '', 'youtube': None, 'threads': 'th-444'}})
        self.assertEqual((status, d['saved']), (200, 3))
        file = self.root / 'social.accounts.json'
        self.assertEqual(file.read_text(), json.dumps({'instagram': 'ig-222', 'facebook': 'fb-333', 'threads': 'th-444'}, indent=2))
        self.assertEqual(social_drafts.chosen_accounts([], file), {'instagram': 'ig-222', 'facebook': 'fb-333', 'threads': 'th-444'})  # the sender reads it as is
        self.assertEqual(d['chosen']['instagram'], {'id': 'ig-222', 'name': 'acme_second'})
        self.assertEqual(self.call('/api/state')[1]['planner']['chosen']['facebook'], {'id': 'fb-333', 'name': 'Acme Roofing'})
        status, d, _ = self.call('/api/accounts', {'accounts': {'instagram': '', 'facebook': 'fb-333'}})  # the page sends every platform, so this replaces the file
        self.assertEqual((status, json.loads(file.read_text())), (200, {'facebook': 'fb-333'}))
        self.assertEqual(self.calls(), ['accounts --json'])  # saving calls nothing

    def test_save_refuses_unknown_platforms_and_accounts_not_in_the_last_listing(self):
        file = self.root / 'social.accounts.json'
        self.assertEqual(self.call('/api/accounts', {'accounts': {'instagram': 'ig-111'}})[0], 400)  # nothing has been listed yet
        self.listed()
        for bad in ({'accounts': {'myspace': 'ig-111'}}, {'accounts': {'../etc': 'x'}}, {'accounts': {'instagram': 'ig-999'}}, {'accounts': {'facebook': 'ig-111'}},
                    {'accounts': {'instagram': 'ig-111', 'tiktok': 'made-up'}}, {'accounts': {'instagram': ['ig-111']}}, {'accounts': {'instagram': 7}},
                    {'accounts': ['instagram=ig-111']}, {'accounts': None}, {}, []):
            status, d, _ = self.call('/api/accounts', bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(d['error'])
        self.assertFalse(file.exists())
        file.write_text(json.dumps({'linkedin': 'li-from-terminal', 'mastodon': 'ma-1'}))  # chosen in a terminal earlier
        status, d, _ = self.call('/api/accounts', {'accounts': {'linkedin': 'li-from-terminal', 'mastodon': 'ma-1', 'instagram': 'ig-111'}})
        self.assertEqual((status, d['saved']), (200, 3))  # a choice already saved may stay
        self.assertEqual(self.call('/api/accounts', {'accounts': {'linkedin': 'li-other'}})[0], 400)
        self.assertEqual(json.loads(file.read_text()), {'linkedin': 'li-from-terminal', 'mastodon': 'ma-1', 'instagram': 'ig-111'})

    def test_saved_choices_show_on_load_without_any_call(self):
        (self.root / 'social.accounts.json').write_text(json.dumps({'instagram': 'ig-111', 'bad key!': 'x', 'tiktok': 5}))
        p = self.call('/api/state')[1]['planner']
        self.assertEqual(p['chosen'], {'instagram': {'id': 'ig-111', 'name': ''}})  # no name until the accounts are looked up
        self.assertEqual((p['found'], p['accounts']), ([], True))
        self.assertEqual(self.calls(), [])

    def test_checklist_follows_the_real_state(self):
        self.assertEqual(self.call('/api/state')[1]['checklist'], {'settings': True, 'accounts': False, 'reviewed': False})
        (self.root / 'social.accounts.json').write_text('{}')
        self.make_run('draft', approved=False)
        self.assertEqual(self.call('/api/state')[1]['checklist'], {'settings': True, 'accounts': False, 'reviewed': False})
        (self.root / 'social.accounts.json').write_text(json.dumps({'instagram': 'ig-111'}))
        self.assertEqual(self.call('/api/state')[1]['checklist'], {'settings': True, 'accounts': True, 'reviewed': False})
        self.make_run('ready', approved=True)
        self.assertEqual(self.call('/api/state')[1]['checklist'], {'settings': True, 'accounts': True, 'reviewed': True})
        self.assertEqual(self.calls(), [])

    def test_page_has_the_panel_and_checklist_in_plain_words(self):
        text = self.call('/')[1].decode()
        for words in ('Where posts go', 'Find my connected accounts', 'Do not post here', 'First time here', 'Sending settings found', 'Accounts chosen', 'First run reviewed'):
            self.assertIn(words, text)
        self.assertNotIn('highlevel', text.lower())
        self.assertEqual(text.count('F97316'), 1)  # orange is for the main button only


class WherePostsGoWithoutSettings(AppCase):
    environ = {'HIGHLEVEL_TOKEN': 'tok-secret-123', 'HIGHLEVEL_LOCATION_ID': '  '}

    def test_missing_settings_are_named_and_nothing_is_called(self):
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        status, d, _ = self.call('/api/accounts/find', {})
        self.assertEqual(status, 412)
        self.assertEqual(d['missing'], ['HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID'])
        self.assertIn('These settings are missing on this computer: HIGHLEVEL_LOCATION_ID, HIGHLEVEL_USER_ID', d['error'])
        self.assertNotIn('tok-secret-123', json.dumps(d))
        self.assertEqual(self.calls(), [])
        s = self.call('/api/state')[1]
        self.assertEqual((s['checklist']['settings'], s['planner']['found']), (False, []))


class PlanSummary(AppCase):
    def test_summary_counts_posts_platforms_and_items(self):
        lines = ['Short-05: no account chosen for tiktok', 'Quote-01: no account chosen for tiktok', 'Quote-01: youtube cannot take this kind of post']
        lines += [f'2031-01-0{n}T12:15  {p:<10} {"short-0%d" % n:<12} 1 file(s)  Speed to lead wins.' for n in range(1, 6) for p in ('instagram', 'facebook', 'youtube', 'linkedin')]
        lines += [f'2031-01-1{n}T12:15  {p:<10} {"quote-0%d" % n:<12} 1 file(s)  Track every call.' for n in range(1, 4) for p in ('instagram', 'facebook')]
        lines += ['26 post(s) ready as drafts. Nothing was sent. Add --send to save them.']
        plan = app.plan_summary(lines)
        self.assertEqual(plan['summary'], '8 posts to 4 platforms, 26 items. Skipped: tiktok (no account chosen); youtube (cannot take 1 post).')
        self.assertEqual(plan['no_account'], ['tiktok'])
        by = {p['post']: p for p in plan['posts']}
        self.assertEqual(by['short-05'], {'post': 'short-05', 'to': ['instagram', 'facebook', 'youtube', 'linkedin'], 'skipped': [{'platform': 'tiktok', 'why': 'no account chosen'}]})
        self.assertEqual(by['quote-01']['skipped'], [{'platform': 'tiktok', 'why': 'no account chosen'}, {'platform': 'youtube', 'why': 'cannot take this kind of post'}])
        self.assertEqual(app.plan_summary(['2031-01-01T12:15  instagram  quote-01     1 file(s)  Hi'])['summary'], '1 post to 1 platform, 1 item.')
        nothing = app.plan_summary(['Short-01: no account chosen for instagram', 'Short-01: no account chosen for tiktok', '0 post(s) ready as drafts.'])
        self.assertEqual(nothing['summary'], 'Nothing would be sent. Skipped: instagram, tiktok (no account chosen).')
        self.assertEqual(nothing['posts'], [{'post': 'short-01', 'to': [], 'skipped': [{'platform': 'instagram', 'why': 'no account chosen'}, {'platform': 'tiktok', 'why': 'no account chosen'}]}])
        self.assertIsNone(app.plan_summary(['The schedule is not approved.', '']))
        sent = app.plan_summary(['Short-01 (instagram): draft saved', 'Short-01 (facebook): already sent, skipped', 'Short-01: no account chosen for tiktok', '1 post(s) saved as drafts.'], sent=True)
        self.assertEqual(sent['summary'], '1 post to 2 platforms, 2 items sent or already there. Skipped: tiktok (no account chosen).')

    def test_summary_says_which_shape_each_platform_gets(self):
        lines = ['2031-01-07T12:15  instagram  short-01     1 file(s) [vertical]  Speed to lead wins.', '2031-01-07T12:15  facebook   short-01     1 file(s) [feed]  Speed to lead wins.',
                 '2031-01-07T12:15  linkedin   short-01     1 file(s) [square]  Speed to lead wins.', '2031-01-08T12:15  instagram  quote-01     1 file(s)  [feed] is a word in this post.']
        plan = app.plan_summary(lines)
        self.assertEqual(plan['summary'], '2 posts to 3 platforms, 4 items.')
        self.assertEqual(plan['posts'][0], {'post': 'short-01', 'to': ['instagram', 'facebook', 'linkedin'], 'skipped': [], 'shapes': {'instagram': 'vertical', 'facebook': '4:5', 'linkedin': 'square'}})
        self.assertEqual(plan['posts'][1], {'post': 'quote-01', 'to': ['instagram'], 'skipped': []})
        sent = app.plan_summary(['short-01 (facebook): draft saved, feed file', 'short-01 (instagram): scheduled for 2031-01-07T12:15, vertical file', 'short-01 (linkedin): already sent, skipped'], sent=True)
        self.assertEqual(sent['posts'][0], {'post': 'short-01', 'to': ['facebook', 'instagram', 'linkedin'], 'skipped': [], 'shapes': {'facebook': '4:5', 'instagram': 'vertical'}})
        self.assertEqual(sent['summary'], '1 post to 3 platforms, 3 items sent or already there.')

    def test_summary_reads_what_the_real_plan_command_prints(self):
        run = self.make_run()
        (run / 'cards' / 'bold').mkdir(parents=True)
        (run / 'cards' / 'bold' / 'quote-01.png').write_bytes(b'png')
        said = io.StringIO()
        with mock.patch.object(social_drafts, 'ACCOUNTS', self.root / 'none.json'), mock.patch.object(social_drafts, 'call', side_effect=AssertionError('no network')), contextlib.redirect_stdout(said):
            social_drafts.main(['plan', str(run / 'schedule.json'), '--account', 'instagram=IG'])
        lines = [self.ws.plain(l.rstrip()) for l in said.getvalue().splitlines() if l.strip()]
        plan = app.plan_summary(lines)
        self.assertEqual(plan['summary'], '2 posts to 1 platform, 2 items. Skipped: tiktok (no account chosen).')
        self.assertEqual(plan['posts'], [{'post': 'short-01', 'to': ['instagram'], 'skipped': [{'platform': 'tiktok', 'why': 'no account chosen'}]}, {'post': 'quote-01', 'to': ['instagram'], 'skipped': []}])

    def test_check_what_will_be_sent_carries_the_summary(self):
        self.make_run(approved=False)
        (self.root / 'plan.txt').write_text('short-01: no account chosen for tiktok\n2031-01-07T12:15  instagram  short-01     1 file(s)  Speed to lead wins the work.\n1 post(s) ready as drafts. Nothing was sent.\n')
        status, d, _ = self.call('/api/runs/demo/send', {'mode': 'preview'})
        t = self.task(d['task'])
        self.assertEqual(t['plan']['summary'], '1 post to 1 platform, 1 item. Skipped: tiktok (no account chosen).')
        self.assertEqual(t['lines'][0], 'Short-01: no account chosen for tiktok')  # the raw lines are still there


class AccountsCommand(unittest.TestCase):
    ANSWER = {'results': {'accounts': [{'platform': 'Instagram', 'name': 'acmeroofing', 'id': 'ig-111', 'avatar': 'x'}, {'platform': 'facebook', 'name': 'Acme Roofing', 'id': 'fb-333'}, {'platform': 'tiktok', 'name': 'no id'}]}}

    def run_cli(self, *args, file):
        said, asked = io.StringIO(), []
        def fake_call(method, path, *a, **k):
            asked.append((method, path))
            return self.ANSWER
        with mock.patch.object(social_drafts, 'call', fake_call), mock.patch.object(social_drafts, 'ACCOUNTS', file), \
                mock.patch.dict(os.environ, {'HIGHLEVEL_LOCATION_ID': 'loc-9876'}), contextlib.redirect_stdout(said):
            social_drafts.main(['accounts', *args])
        return said.getvalue(), asked

    def test_accounts_come_back_as_data_and_the_old_commands_still_work(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'social.accounts.json'
            want = [{'platform': 'instagram', 'name': 'acmeroofing', 'id': 'ig-111'}, {'platform': 'facebook', 'name': 'Acme Roofing', 'id': 'fb-333'}]
            out, asked = self.run_cli('--json', file=file)
            self.assertEqual((json.loads(out), asked), (want, [('GET', '/social-media-posting/loc-9876/accounts')]))
            self.assertFalse(file.exists())
            self.assertEqual(self.run_cli(file=file)[0], 'instagram\tacmeroofing\tig-111\nfacebook\tAcme Roofing\tfb-333\n')
            out, _ = self.run_cli('--save', 'instagram=ACMEroofing', file=file)
            self.assertIn('Saved 1 accounts to social.accounts.json', out)
            self.assertEqual(file.read_text(), json.dumps({'instagram': 'ig-111'}, indent=2))
            with self.assertRaises(SystemExit):
                self.run_cli('--save', 'facebook=Nobody', file=file)


class FakePlanner:
    """Stands in for social_drafts.call: answers the two read-only questions the Connect card asks. Nothing reaches the internet."""
    USERS = [{'id': 'user-5432', 'name': 'Jo Smith', 'email': 'jo@example.com'}]

    def __init__(self, users=None, good=KEY, users_status=None):
        self.users, self.good, self.users_status, self.asked = self.USERS if users is None else users, good, users_status, []

    def __call__(self, method, path, body=None, content_type='application/json', base=None, token=None, timeout=120):
        self.asked.append((method, path))
        if token != self.good:  # the planner's own words carry the key back, as a worst case
            raise social_drafts.Refused(f'HighLevel refused the request (401): {{"message":"Invalid token {token}"}}', 401)
        if path == '/locations/loc-9876':
            return {'location': {'id': 'loc-9876', 'name': 'Acme Roofing'}}
        if path.startswith('/locations/'):
            raise social_drafts.Refused('HighLevel refused the request (403): {"message":"No access"}', 403)
        if path == '/users/?locationId=loc-9876':
            if self.users_status:
                raise social_drafts.Refused(f'HighLevel refused the request ({self.users_status}): scope', self.users_status)
            return {'users': self.users}
        raise AssertionError(path)


class Connect(AppCase):
    environ = {}
    TEAM = [{'id': 'user-5432', 'name': 'Jo Smith', 'email': 'jo@example.com'}, {'id': 'user-7777', 'name': 'Sam Lee', 'email': 'sam@example.com'}]

    def planner(self, **k):
        fake = FakePlanner(**k)
        patch = mock.patch.object(social_drafts, 'call', fake)
        patch.start()
        self.addCleanup(patch.stop)
        return fake

    def connect(self, token=KEY, location='loc-9876'):
        return self.call('/api/connect', {'token': token, 'location': location})

    def view(self):
        return self.call('/api/state')[1]['planner']['connection']

    def everything_written(self):
        """Every file under the app's folder except the stand-in tool's own note of the environment it was given."""
        return '\n'.join(f.read_text(errors='replace') for f in self.root.rglob('*') if f.is_file() and f.name != 'given-env.json')

    def test_not_connected_says_so_and_calls_nothing(self):
        fake = self.planner()
        s = self.call('/api/state')[1]
        self.assertEqual(s['planner']['connection'], {'mode': 'none', 'connected': False, 'name': '', 'ending': '', 'stored': None, 'location': '', 'user': '', 'user_name': '',
                                                      'in_environment': [], 'needs_user': False, 'users': []})
        self.assertEqual((s['checklist']['settings'], s['planner']['missing']), (False, list(app.PLANNER_ENV)))
        status, d, _ = self.call('/api/accounts/find', {})
        self.assertEqual(status, 412)
        self.assertIn('Your social planner is not connected yet', d['error'])
        self.make_run(approved=True)
        status, d, _ = self.call('/api/runs/demo/send', {'mode': 'drafts'})
        self.assertEqual(status, 412)
        self.assertIn('Nothing was sent. Your social planner is not connected yet', d['error'])
        self.assertEqual((self.calls(), fake.asked, self.config.exists()), ([], [], False))

    def test_a_bad_key_is_refused_and_nothing_is_saved(self):
        fake = self.planner()
        status, d, _ = self.connect(token='wrong-key-000011112222')
        self.assertEqual(status, 400)
        self.assertEqual(d['error'], 'That key was not accepted. Copy the whole key again and paste it here. Nothing was saved.')
        self.assertEqual(fake.asked, [('GET', '/locations/loc-9876')])  # the team is not asked for with a key that failed
        status, d, _ = self.connect(location='loc-other')
        self.assertEqual(status, 400)
        self.assertIn('That key cannot see this location: check the Location ID and that the key has the permissions listed', d['error'])
        for body in ({'token': 'short', 'location': 'loc-9876'}, {'token': 'has a space in the middle', 'location': 'loc-9876'}, {'token': KEY, 'location': 'no!'},
                     {'token': KEY}, {'token': 5, 'location': 'loc-9876'}, {'token': KEY + '\nX-Evil: 1', 'location': 'loc-9876'}, [], {}):
            status, d, _ = self.call('/api/connect', body)
            self.assertEqual(status, 400, body)
            self.assertNotIn(KEY, json.dumps(d))
        self.assertEqual(len(fake.asked), 2)  # badly shaped values are never sent anywhere
        self.assertFalse(self.config.exists())
        self.assertEqual(self.view()['mode'], 'none')
        self.assertNotIn('wrong-key-000011112222', self.everything_written())

    def test_one_team_member_is_picked_for_you_and_the_key_never_comes_back(self):
        fake = self.planner()
        status, d, r = self.connect(token='  ' + KEY + '\n', location='https://app.example.com/v2/location/loc-9876/dashboard')  # the whole address pasted
        self.assertEqual(status, 200, d)
        want = {'mode': 'saved', 'connected': True, 'name': 'Acme Roofing', 'ending': '9f8e', 'stored': 'file', 'location': 'loc-9876', 'user': 'user-5432', 'user_name': 'Jo Smith',
                'in_environment': [], 'needs_user': False, 'users': []}
        self.assertEqual(d, {'connection': want, 'users_problem': ''})
        self.assertEqual(fake.asked, [('GET', '/locations/loc-9876'), ('GET', '/users/?locationId=loc-9876')])
        s = self.call('/api/state')[1]
        self.assertEqual((s['planner']['connection'], s['planner']['missing'], s['checklist']['settings']), (want, [], True))
        self.assertNotIn(KEY, json.dumps(d) + json.dumps(s) + self.call('/')[1].decode())
        file = self.config / 'connection.json'
        self.assertEqual(json.loads(file.read_text()), {'token': KEY, 'token_in': 'file', 'location': 'loc-9876', 'name': 'Acme Roofing', 'user': 'user-5432', 'user_name': 'Jo Smith'})
        self.assertNotIn(self.root, file.resolve().parents)
        self.assertNotIn(ROOT.resolve(), file.resolve().parents)
        if os.name == 'posix':
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        fresh = app.Workspace(self.root, environ={})  # the app started again: still connected, nothing asked
        try:
            self.assertEqual(fresh.connection_view(), want)
        finally:
            fresh.stop()
        self.assertEqual(len(fake.asked), 2)

    def test_tools_are_given_the_saved_connection_and_no_output_shows_the_key(self):
        self.planner()
        self.connect()
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        status, d, _ = self.call('/api/accounts/find', {})
        self.assertEqual((status, d['found']), (200, FOUND[:4]))
        given = json.loads((self.root / 'given-env.json').read_text())
        self.assertEqual(given, {'HIGHLEVEL_TOKEN': KEY, 'HIGHLEVEL_LOCATION_ID': 'loc-9876', 'HIGHLEVEL_USER_ID': 'user-5432'})
        self.make_run(approved=True)
        status, d, _ = self.call('/api/runs/demo/send', {'mode': 'drafts'})
        self.assertEqual(status, 202, d)
        t = self.task(d['task'])
        self.assertIn('Your social planner refused the request (401) for [hidden]', t['lines'])  # the stand-in tool printed the key it was given
        self.assertNotIn(KEY, json.dumps(t))
        (self.root / 'accounts.json').unlink()
        status, d, _ = self.call('/api/accounts/find', {})  # the stand-in's refusal repeats the key it was given
        self.assertEqual((status, d['error']), (502, 'Your accounts could not be listed. Your social planner refused the request (401): bad token [hidden]'))
        video = self.add_video()
        self.assertEqual(self.call('/api/start', {'file': video, 'name': 'talk'})[0], 202)
        (self.root / 'go-talk').touch()
        self.wait(lambda: self.job('talk')['state'] == 'done', 'run to finish')
        self.assertIn('[talk] Done', (self.root / 'out' / 'runs' / 'talk' / 'app.log').read_text())
        self.assertNotIn(KEY, self.everything_written())  # not in app.log, the kept account list, the schedule or anything else in the folder
        self.assertNotIn(KEY, json.dumps(self.call('/api/state')[1]))

    def test_several_team_members_means_the_owner_chooses(self):
        fake = self.planner(users=self.TEAM)
        status, d, _ = self.connect()
        self.assertEqual(status, 200, d)
        c = d['connection']
        self.assertEqual((c['connected'], c['needs_user'], c['user'], c['users']), (True, True, '', self.TEAM))
        self.assertEqual(self.call('/api/state')[1]['planner']['missing'], ['HIGHLEVEL_USER_ID'])
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        self.assertEqual(self.call('/api/accounts/find', {})[0], 200)  # accounts can be looked up before a person is chosen
        self.make_run(approved=True)
        status, d, _ = self.call('/api/runs/demo/send', {'mode': 'drafts'})
        self.assertEqual(status, 412)
        self.assertIn('Choose who posts go out as', d['error'])
        for bad in ({'user': 'user-0000'}, {'user': ''}, {'user': ['user-5432']}, {}, []):
            self.assertEqual(self.call('/api/connect/user', bad)[0], 400, bad)
        self.assertEqual(connection.load({})['user'], '')
        status, d, _ = self.call('/api/connect/user', {'user': 'user-7777'})
        self.assertEqual(status, 200, d)
        c = d['connection']
        self.assertEqual((c['user'], c['user_name'], c['needs_user'], c['users']), ('user-7777', 'Sam Lee', False, []))
        self.assertEqual(self.call('/api/state')[1]['checklist']['settings'], True)
        self.assertEqual(self.call('/api/runs/demo/send', {'mode': 'drafts'})[0], 202)
        self.assertEqual(len(fake.asked), 2)

    def test_a_team_that_cannot_be_listed_does_not_undo_the_connection(self):
        fake = self.planner(users_status=403)
        status, d, _ = self.connect()
        self.assertEqual(status, 200, d)
        self.assertEqual((d['connection']['connected'], d['connection']['needs_user'], d['connection']['users']), (True, True, []))
        self.assertIn('Add the "View Users" permission (users.readonly)', d['users_problem'])
        self.assertNotIn(KEY, json.dumps(d))
        fake.users_status = None
        status, d, _ = self.call('/api/connect/users', {})  # "Load my team" after the permission was added: one person, so it is chosen
        self.assertEqual((status, d['connection']['user'], d['users_problem']), (200, 'user-5432', ''))
        self.assertEqual(self.call('/api/disconnect', {})[0], 200)
        fake.users_status = 403
        self.connect()
        status, d, _ = self.call('/api/connect/user', {'user': 'typed-user-id-1'})  # no list to choose from, so a typed ID is taken
        self.assertEqual((status, d['connection']['user']), (200, 'typed-user-id-1'))
        self.assertEqual(self.call('/api/connect/user', {'user': 'bad id!'})[0], 400)

    def test_disconnect_removes_the_saved_connection(self):
        self.planner()
        self.connect()
        self.assertTrue((self.config / 'connection.json').exists())
        status, d, _ = self.call('/api/disconnect', {})
        self.assertEqual((status, d['connection']['mode'], d['connection']['ending']), (200, 'none', ''))
        self.assertFalse(self.config.exists())
        s = self.call('/api/state')[1]
        self.assertEqual((s['planner']['connection']['connected'], s['checklist']['settings']), (False, False))
        self.assertEqual(self.call('/api/accounts/find', {})[0], 412)
        self.assertEqual(self.call('/api/connect/users', {})[0], 409)
        self.assertEqual(self.call('/api/connect/user', {'user': 'user-5432'})[0], 409)

    def test_connecting_needs_the_page_token_and_this_page(self):
        fake = self.planner()
        body = {'token': KEY, 'location': 'loc-9876'}
        for path in ('/api/connect', '/api/connect/users', '/api/connect/user', '/api/disconnect'):
            self.assertEqual(self.call(path, body, token=False)[0], 403, path)
            self.assertEqual(self.call(path, body, token=False, headers={'X-App-Token': 'wrong'})[0], 403, path)
            self.assertEqual(self.call(path, body, headers={'Origin': 'https://evil.example'})[0], 403, path)
            self.assertEqual(self.call(path, body, headers={'Sec-Fetch-Site': 'cross-site'})[0], 403, path)
            self.assertEqual(self.call(path, body, headers={'Host': 'evil.example'})[0], 403, path)
            self.assertEqual(self.call(path, method='GET')[0], 404, path)
        self.assertEqual((fake.asked, self.config.exists()), ([], False))

    def test_a_command_line_change_shows_without_restarting(self):
        self.assertEqual(self.view()['mode'], 'none')
        connection.save(token=KEY, location='loc-9876', user='user-5432')  # `connection.py set` in a terminal while the app is open
        v = self.view()
        self.assertEqual((v['mode'], v['ending'], v['name']), ('saved', '9f8e', ''))
        connection.forget()
        self.assertEqual(self.view()['mode'], 'none')

    def test_page_has_the_connect_card_in_plain_words(self):
        text = self.call('/')[1].decode()
        for words in ('Connect your social planner', 'Private Integration key', 'Open your sub-account in the browser. The Location ID is the part after /location/ in the address.',
                      'Test and save', 'Disconnect', 'Posts go out as', 'Names can differ slightly: tick the ones that match.', 'socialplanner/post.write', 'socialplanner/post.readonly',
                      'socialplanner/account.readonly', 'medias.write', 'medias.readonly', 'users.readonly', 'locations.readonly', 'docs/CONNECT.md'):
            self.assertIn(words, text)
        field = text[text.index('<input type="password"'):].split('>', 1)[0]
        self.assertIn('autocomplete="off"', field)
        self.assertNotIn('value=', field)  # never filled in for you
        self.assertEqual(text.count('type="password"'), 1)
        self.assertNotIn('highlevel', text.lower())
        self.assertNotIn('localStorage', text)  # the key is not kept by the page either


class ConnectWithAKeychain(Connect):
    keyring = FakeKeyring()

    def setUp(self):
        type(self).keyring = self.keyring = FakeKeyring()
        super().setUp()

    def test_one_team_member_is_picked_for_you_and_the_key_never_comes_back(self):
        self.planner()
        status, d, _ = self.connect()
        self.assertEqual((status, d['connection']['stored'], d['connection']['ending']), (200, 'keychain', '9f8e'))
        self.assertEqual(list(self.keyring.items.values()), [KEY])
        self.assertNotIn(KEY, (self.config / 'connection.json').read_text())
        self.assertEqual(self.call('/api/disconnect', {})[0], 200)
        self.assertEqual((self.keyring.items, self.config.exists()), ({}, False))


class ConnectFromTheEnvironment(AppCase):
    def test_the_card_only_reports_and_nothing_can_be_changed(self):
        with mock.patch.object(social_drafts, 'call', FakePlanner()) as fake:
            c = self.call('/api/state')[1]['planner']['connection']
            self.assertEqual(c, {'mode': 'environment', 'connected': True, 'name': '', 'ending': '-123', 'stored': 'environment', 'location': 'loc-9876', 'user': 'user-5432', 'user_name': '',
                                 'in_environment': list(app.PLANNER_ENV), 'needs_user': False, 'users': []})
            for path, body in (('/api/connect', {'token': KEY, 'location': 'loc-9876'}), ('/api/disconnect', {}), ('/api/connect/users', {}), ('/api/connect/user', {'user': 'user-7777'})):
                status, d, _ = self.call(path, body)
                self.assertEqual(status, 409, path)
                self.assertIn('set in the environment', d['error'])
            self.assertEqual((fake.asked, self.config.exists()), ([], False))

    def test_the_environment_wins_over_a_saved_connection(self):
        connection.save(token=KEY, location='loc-saved', user='user-saved')
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        self.assertEqual(self.call('/api/accounts/find', {})[0], 200)
        self.assertEqual(json.loads((self.root / 'given-env.json').read_text()), ENV)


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
