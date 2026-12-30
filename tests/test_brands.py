"""Client brands: a run renders in the brand it was started with, and sends only through that brand's accounts and connection."""
import contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT
import connection, learn, social_drafts, white_label
from test_app import AppCase, FOUND, POSTS
from test_connection import KEY, isolate

LIVE = json.dumps({'id': 'first', 'name': 'First Co', 'colors': {'background': '#1A1D27', 'foreground': '#ffffff', 'accent': '#F97316', 'muted': '#9aa7bd', 'accentSoft': '#FB923C', 'deep': '#13151D'},
                   'fonts': {'heading': 'Inter', 'body': 'Inter', 'mono': 'JetBrains Mono'}, 'logo': 'brand/logo.webp', 'handle': '@first', 'vocabulary': {'Furst': 'First'}}, indent=3) + '\n\n'
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 40


def make_root(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    root = Path(tmp.name).resolve()
    (root / 'profiles').mkdir()
    (root / 'brand.config.json').write_text(LIVE)
    return root


class Store(unittest.TestCase):
    def setUp(self):
        self.root = make_root(self)
        self.acme = white_label.save_brand({'name': 'Acme Roofing', 'accent': '#22D3EE', 'handle': '@acme', 'url': 'acme.example', 'cta_slide': 'Follow Acme.', 'vocabulary': 'Acne -> Acme\n\nG A F => GAF'}, self.root)

    def test_adding_a_brand_writes_a_profile_and_leaves_the_active_brand_alone(self):
        self.assertEqual(self.acme, 'acme-roofing')
        saved = json.loads((self.root / 'profiles' / 'acme-roofing.json').read_text())
        self.assertEqual((saved['name'], saved['colors']['accent'], saved['handle'], saved['vocabulary']), ('Acme Roofing', '#22D3EE', '@acme', {'Acne': 'Acme', 'G A F': 'GAF'}))
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)
        listed = white_label.brands(self.root)
        self.assertEqual([(b['id'], b['active']) for b in listed], [('first', True), ('acme-roofing', False)])
        for bad, words in (({'name': 'Acme Roofing', 'accent': '#22D3EE'}, 'already a brand'), ({'name': '', 'accent': '#22D3EE'}, 'name is required'), ({'name': 'X Co', 'accent': 'blue'}, 'hex color'),
                           ({'name': 'Dark Co', 'accent': '#111111'}, 'needs 3:1'), ({'name': 'W Co', 'accent': '#22D3EE', 'vocabulary': 'no arrow here'}, 'line 1')):
            with self.assertRaises(ValueError) as stop:
                white_label.save_brand(bad, self.root)
            self.assertIn(words, str(stop.exception))
        self.assertEqual(len(white_label.brands(self.root)), 2)

    def test_switching_away_and_back_restores_the_brand_file_byte_for_byte(self):
        self.assertEqual(white_label.switch('first', self.root)['name'], 'First Co')  # already active: nothing is written
        self.assertFalse((self.root / white_label.STATE).exists())
        config = white_label.switch('acme-roofing', self.root)
        self.assertEqual((config['name'], config['colors']['accent'], config['handle'], config['logo'], config['vocabulary']), ('Acme Roofing', '#22D3EE', '@acme', '', {'Acne': 'Acme', 'G A F': 'GAF'}))
        self.assertNotIn('accentSoft', config['colors'])  # none of the first brand's shades, logo or words carry over
        self.assertEqual(white_label.active_id(self.root), 'acme-roofing')
        white_label.switch('first', self.root)
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)
        with self.assertRaises(ValueError):
            white_label.switch('nobody', self.root)
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)

    def test_what_was_saved_before_brands_belongs_to_the_first_brand_for_good(self):
        (self.root / 'social.accounts.json').write_text(json.dumps({'instagram': 'ig-first'}))  # the old flat file
        self.assertEqual(white_label.accounts('first', root=self.root), {'instagram': 'ig-first'})
        self.assertEqual(white_label.accounts('acme-roofing', root=self.root), {})
        white_label.switch('acme-roofing', self.root)  # now another brand is active
        self.assertEqual(white_label.owner(self.root), 'first')
        self.assertEqual(white_label.accounts(None, root=self.root), {}, 'the flat file is not read as the newly active brand')
        self.assertEqual(white_label.accounts('first', root=self.root), {'instagram': 'ig-first'})
        white_label.save_accounts({'facebook': 'fb-acme'}, 'acme-roofing', root=self.root)
        self.assertEqual(json.loads((self.root / 'social.accounts.json').read_text()), {'first': {'instagram': 'ig-first'}, 'acme-roofing': {'facebook': 'fb-acme'}})
        white_label.save_accounts({'instagram': 'ig-new'}, 'first', root=self.root)
        self.assertEqual((white_label.accounts('first', root=self.root), white_label.accounts('acme-roofing', root=self.root)), ({'instagram': 'ig-new'}, {'facebook': 'fb-acme'}))

    def test_one_brand_keeps_the_flat_accounts_file(self):
        white_label.save_accounts({'instagram': 'ig-first'}, None, root=self.root)
        self.assertEqual((self.root / 'social.accounts.json').read_text(), json.dumps({'instagram': 'ig-first'}, indent=2))
        self.assertEqual(social_drafts.chosen_accounts(['tiktok=tt-1'], self.root / 'social.accounts.json'), {'instagram': 'ig-first', 'tiktok': 'tt-1'})
        self.assertEqual(social_drafts.chosen_accounts([], self.root / 'social.accounts.json', 'acme-roofing'), {})

    def test_changing_a_brand_keeps_what_was_not_changed(self):
        white_label.save_brand({'handle': '@firstco', 'accent': '#A3E635'}, self.root, 'first')  # the active brand: brand.config.json itself
        live = json.loads((self.root / 'brand.config.json').read_text())
        self.assertEqual((live['handle'], live['colors']['accent'], live['colors']['deep'], live['logo'], live['vocabulary']), ('@firstco', '#A3E635', '#13151D', 'brand/logo.webp', {'Furst': 'First'}))
        self.assertNotIn('accentSoft', live['colors'], 'shades of the old accent are worked out again')
        white_label.save_brand({'name': 'Acme Roofing Co', 'vocabulary': {}}, self.root, 'acme-roofing')
        saved = json.loads((self.root / 'profiles' / 'acme-roofing.json').read_text())
        self.assertEqual((saved['name'], saved['id'], saved['handle'], saved['vocabulary']), ('Acme Roofing Co', 'acme-roofing', '@acme', {}))
        with self.assertRaises(ValueError):
            white_label.save_brand({'accent': '#000001'}, self.root, 'acme-roofing')
        white_label.switch('acme-roofing', self.root); white_label.switch('first', self.root)
        white_label.save_brand({'handle': '@acme2'}, self.root, 'acme-roofing')  # edited while not active, after it has been active once
        self.assertEqual(white_label.switch('acme-roofing', self.root)['handle'], '@acme2')

    def test_logo_goes_in_the_brands_own_folder_and_must_be_a_picture(self):
        self.assertEqual(white_label.save_logo('acme-roofing', 'My Logo.PNG', PNG, self.root), 'brand/acme-roofing/logo.png')
        self.assertEqual((self.root / 'public' / 'brand' / 'acme-roofing' / 'logo.png').read_bytes(), PNG)
        self.assertEqual(next(b for b in white_label.brands(self.root) if b['id'] == 'acme-roofing')['logo'], 'brand/acme-roofing/logo.png')
        for name, body in (('logo.svg', b'<svg onload="x()"/>'), ('logo.png', b'<html>'), ('logo.webp', b'RIFF0000NOPE'), ('../../x.png', b'not a png'), ('logo.png', PNG + b'0' * white_label.MAX_LOGO)):
            with self.assertRaises(ValueError):
                white_label.save_logo('acme-roofing', name, body, self.root)
        with self.assertRaises(ValueError):
            white_label.save_logo('nobody', 'logo.png', PNG, self.root)
        self.assertEqual(json.loads((self.root / 'brand.config.json').read_text())['logo'], 'brand/logo.webp')  # the active brand's logo is untouched


class Runs(unittest.TestCase):
    """What run.py does first (white_label.start_run), and what is remembered in the run's folder."""
    def setUp(self):
        self.root = make_root(self)
        white_label.save_brand({'name': 'Acme Roofing', 'accent': '#22D3EE'}, self.root)
        self.old = learn.BRAND, learn.BRAND_ROOT
        self.addCleanup(lambda: learn.use_brand(*self.old))

    def test_a_run_becomes_its_brand_and_remembers_it(self):
        self.assertEqual(white_label.start_run('acme-roofing', 'Roof Tips', self.root), 'acme-roofing')
        self.assertEqual(white_label.active_id(self.root), 'acme-roofing')
        run = self.root / 'out' / 'runs' / 'roof-tips'
        self.assertEqual(json.loads((run / 'work' / 'brand.json').read_text()), {'id': 'acme-roofing', 'name': 'Acme Roofing'})
        self.assertEqual(white_label.run_brand(run), 'acme-roofing')
        self.assertEqual((learn.BRAND, learn.home()), ('acme-roofing', learn.HOME / 'brands' / 'acme-roofing'))  # its results are its own
        white_label.switch('first', self.root)  # somebody changed the active brand between two goes
        self.assertEqual(white_label.start_run(None, 'roof-tips', self.root), 'acme-roofing', 'a run carried on goes back to its own brand')
        self.assertEqual(white_label.active_id(self.root), 'acme-roofing')
        with self.assertRaises(SystemExit) as stop:
            white_label.start_run('first', 'roof-tips', self.root)
        self.assertIn('was started as Acme Roofing', str(stop.exception))
        self.assertEqual(white_label.active_id(self.root), 'acme-roofing')

    def test_a_run_with_no_brand_asked_uses_the_active_one_and_changes_nothing(self):
        self.assertEqual(white_label.start_run(None, 'plain', self.root), 'first')
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)
        self.assertEqual((learn.BRAND, learn.home()), (None, learn.HOME))
        with self.assertRaises(SystemExit) as stop:
            white_label.start_run('nobody', 'other', self.root)
        self.assertIn('no brand called "nobody"', str(stop.exception))
        empty = Path(tempfile.mkdtemp())
        self.assertEqual(white_label.start_run(None, 'x', empty), '')  # no brand file at all: nothing is written
        self.assertFalse((empty / 'out').exists())

    def test_two_brands_are_never_made_at_once(self):
        (self.root / 'out').mkdir()
        (self.root / 'out' / '.rendering.json').write_text(json.dumps({'pid': os.getppid(), 'brand': 'first', 'run': 'other'}))  # a live process, another brand
        if sys.platform != 'win32':
            with self.assertRaises(SystemExit) as stop:
                white_label.start_run('acme-roofing', 'mine', self.root)
            self.assertIn('Another run is being made as First Co', str(stop.exception))
            self.assertEqual(white_label.active_id(self.root), 'first')
        (self.root / 'out' / '.rendering.json').write_text(json.dumps({'pid': 2 ** 22 + 12345, 'brand': 'first'}))  # left behind by a run that is gone
        self.assertEqual(white_label.start_run('acme-roofing', 'mine', self.root), 'acme-roofing')

    def test_the_brand_is_written_into_the_runs_own_files(self):
        run = self.root / 'out' / 'runs' / 'demo'
        (run / 'work').mkdir(parents=True)
        (run / 'work' / 'choices.json').write_text(json.dumps({'template': 'bold'}))
        (run / 'schedule.json').write_text(json.dumps({'approved': False, 'made_with': {'template': 'bold'}, 'posts': []}))
        white_label.stamp_run(run, 'acme-roofing')
        self.assertEqual(json.loads((run / 'work' / 'choices.json').read_text()), {'template': 'bold', 'brand': 'acme-roofing'})
        self.assertEqual(json.loads((run / 'schedule.json').read_text())['made_with'], {'template': 'bold', 'brand': 'acme-roofing'})
        self.assertEqual(white_label.run_brand(run), 'acme-roofing')
        (run / 'work' / 'brand.json').write_text(json.dumps({'id': 'first'}))
        with self.assertRaises(ValueError):  # the two records disagree: nothing may be sent
            white_label.run_brand(run)
        self.assertEqual(white_label.run_brand(self.root / 'out' / 'runs' / 'none'), '')

    def test_run_py_takes_the_brand_flag_and_the_apps_setting(self):
        import run as runner
        self.assertEqual(runner.parser().parse_args(['v.mp4', '--brand', 'acme-roofing']).brand, 'acme-roofing')
        with mock.patch.dict(os.environ, {'LVVE_BRAND': 'acme-roofing'}):
            self.assertEqual(runner.parser().parse_args(['v.mp4']).brand, 'acme-roofing')
        with mock.patch.dict(os.environ):
            os.environ.pop('LVVE_BRAND', None)
            self.assertIsNone(runner.parser().parse_args(['v.mp4']).brand)


class Sending(unittest.TestCase):
    """The sender (social_drafts.py plan): brand A's posts never go out with brand B's connection or accounts."""
    def setUp(self):
        isolate(self)
        self.root = make_root(self)
        white_label.save_brand({'name': 'Acme Roofing', 'accent': '#22D3EE'}, self.root)
        self.run = self.root / 'out' / 'runs' / 'demo'
        (self.run / 'work').mkdir(parents=True)
        (self.run / 'cards').mkdir()
        (self.run / 'cards' / 'q.png').write_bytes(b'png')
        self.posts = [{'id': 'quote-01', 'kind': 'quote', 'text': 'Track every call.', 'media': ['cards/q.png'], 'platforms': ['instagram'], 'when': '2031-01-08T12:15'}]
        self.write('acme-roofing')
        self.sent = []
        patches = [mock.patch.object(social_drafts, 'ACCOUNTS', self.root / 'social.accounts.json'), mock.patch.object(social_drafts, 'upload', lambda f, base=None: 'https://files.example/q.png'),
                   mock.patch.object(social_drafts, 'call', self.fake_call), mock.patch.object(white_label, 'ROOT', self.root)]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        self.addCleanup(lambda: setattr(social_drafts, 'BRAND', None))
        self.addCleanup(lambda: learn.use_brand(None))

    def write(self, brand, made_with=None):
        (self.run / 'work' / 'brand.json').write_text(json.dumps({'id': brand}))
        (self.run / 'schedule.json').write_text(json.dumps({'approved': True, 'timezone': 'America/New_York', 'made_with': made_with or {}, 'posts': self.posts}))

    def fake_call(self, method, path, body=None, *a, **k):
        self.sent.append((path, social_drafts.env('HIGHLEVEL_TOKEN'), json.loads(body)['accountIds'] if body else None))
        return {'post': {'_id': 'p1'}}

    def plan(self, *flags):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), mock.patch.object(learn, 'HOME', self.root / 'learn'):
            social_drafts.main(['plan', str(self.run / 'schedule.json'), *flags])
        return said.getvalue()

    def connect(self, brand, n):
        connection.save(token=f'key-for-{brand}-000{n}', location=f'loc-{n}', user=f'user-{n}', brand=brand, owner='first')

    def test_a_run_goes_out_through_its_own_brand_whichever_is_active(self):
        self.connect('first', 1); self.connect('acme-roofing', 2)
        white_label.save_accounts({'instagram': 'ig-first'}, 'first', root=self.root)
        white_label.save_accounts({'instagram': 'ig-acme'}, 'acme-roofing', root=self.root)
        self.assertEqual(white_label.active_id(self.root), 'first')  # the other brand is the active one right now
        self.assertIn('1 post(s) saved as drafts', self.plan('--send'))
        self.assertEqual(self.sent, [('/social-media-posting/loc-2/posts', 'key-for-acme-roofing-0002', ['ig-acme'])])

    def test_refuses_and_names_the_brand_when_it_has_no_connection(self):
        self.connect('first', 1)
        white_label.save_accounts({'instagram': 'ig-first'}, 'first', root=self.root)
        white_label.save_accounts({'instagram': 'ig-acme'}, 'acme-roofing', root=self.root)
        with self.assertRaises(SystemExit) as stop:
            self.plan('--send')
        self.assertIn('Acme Roofing is not connected', str(stop.exception))
        self.assertIn('Nothing was sent', str(stop.exception))
        self.assertEqual(self.sent, [])

    def test_refuses_and_names_the_brand_when_it_has_no_accounts(self):
        self.connect('first', 1); self.connect('acme-roofing', 2)
        white_label.save_accounts({'instagram': 'ig-first'}, 'first', root=self.root)  # only the other brand has accounts
        with self.assertRaises(SystemExit) as stop:
            self.plan('--send')
        self.assertIn('No accounts are chosen for Acme Roofing', str(stop.exception))
        self.assertEqual(self.sent, [])
        self.assertIn('Nothing was sent', self.plan())  # looking at the plan is still allowed, and shows the post is skipped
        self.assertIn('no account chosen for instagram', self.plan())

    def test_refuses_a_connection_handed_over_for_another_brand(self):
        self.connect('acme-roofing', 2)
        white_label.save_accounts({'instagram': 'ig-acme'}, 'acme-roofing', root=self.root)
        handed = connection.env_for_subprocess({}, 'first', 'first')  # what the app would hand over for the wrong brand
        self.assertEqual(handed, {})
        self.connect('first', 1)
        handed = connection.env_for_subprocess({}, 'first', 'first')
        with mock.patch.dict(os.environ, handed), self.assertRaises(SystemExit) as stop:
            self.plan('--send')
        self.assertIn('the connection in use belongs to First Co', str(stop.exception))
        self.assertEqual(self.sent, [])

    def test_the_check_itself(self):
        good = {'token': 't', 'location': 'l', 'user': 'u', 'brand': 'acme-roofing'}
        white_label.send_check('acme-roofing', good, {'instagram': 'x'}, self.root, {})
        white_label.send_check('acme-roofing', {**good, 'brand': ''}, {'instagram': 'x'}, self.root, {})  # from the environment: it applies to every brand
        for found, picked, environ, words in (({**good, 'brand': 'first'}, {'instagram': 'x'}, {}, 'belongs to First Co'), (good, {'instagram': 'x'}, {'LVVE_CONNECTION_BRAND': 'first'}, 'belongs to First Co'),
                                              ({**good, 'token': ''}, {'instagram': 'x'}, {}, 'Acme Roofing is not connected'), (good, {}, {}, 'No accounts are chosen for Acme Roofing')):
            with self.assertRaises(SystemExit) as stop:
                white_label.send_check('acme-roofing', found, picked, self.root, environ)
            self.assertIn(words, str(stop.exception))

    def test_refuses_when_the_runs_two_records_disagree(self):
        self.connect('first', 1); self.connect('acme-roofing', 2)
        white_label.save_accounts({'instagram': 'ig-acme'}, 'acme-roofing', root=self.root)
        self.write('acme-roofing', {'brand': 'first'})
        with self.assertRaises(SystemExit) as stop:
            self.plan('--send')
        self.assertIn('Nothing was sent', str(stop.exception))
        self.assertEqual(self.sent, [])

    def test_a_run_from_before_brands_is_the_first_brands(self):
        (self.run / 'work' / 'brand.json').unlink()
        self.connect('first', 1); self.connect('acme-roofing', 2)
        (self.root / 'social.accounts.json').write_text(json.dumps({'instagram': 'ig-first'}))
        white_label.switch('acme-roofing', self.root)  # another brand is active when the old run is sent
        self.plan('--send')
        self.assertEqual(self.sent, [('/social-media-posting/loc-1/posts', 'key-for-first-0001', ['ig-first'])])


RUNNER = r'''
import json, os, pathlib, sys
name = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--name='))
root = pathlib.Path.cwd()
(root / f'seen-{name}.json').write_text(json.dumps({'asked': os.environ.get('LVVE_BRAND'), 'active': json.loads((root / 'brand.config.json').read_text()).get('id')}))
run = root / 'out' / 'runs' / name
(run / 'work').mkdir(parents=True, exist_ok=True)
(run / 'work' / 'brand.json').write_text(json.dumps({'id': os.environ.get('LVVE_BRAND')}))
(run / 'index.html').write_text('<main>review</main><footer><div></div></footer>')
print(f'[{name}] Done: 0 shorts', flush=True)
'''


class InTheApp(AppCase):
    environ = {}

    def setUp(self):
        super().setUp()
        (self.root / 'brand.config.json').write_text(LIVE)
        for f in (self.root / 'profiles').glob('*.json'):
            f.unlink()
        (self.root / 'runner.py').write_text(RUNNER)
        self.ws.tools['run'] = [sys.executable, str(self.root / 'runner.py')]
        status, d, _ = self.call('/api/brands', {'name': 'Acme Roofing', 'accent': '#22D3EE', 'handle': '@acme', 'words': 'Acne -> Acme'})
        self.assertEqual((status, d['brand']), (201, 'acme-roofing'), d)

    def brands(self):
        return {b['id']: b for b in self.call('/api/state')[1]['brands']['list']}

    def test_panel_lists_adds_changes_and_makes_active(self):
        b = self.brands()
        self.assertEqual([(x['id'], x['active'], x['connected'], x['accounts']) for x in b.values()], [('first', True, False, 0), ('acme-roofing', False, False, 0)])
        self.assertEqual((b['acme-roofing']['accent'], b['acme-roofing']['handle'], b['acme-roofing']['words']), ('#22D3EE', '@acme', 'Acne -> Acme'))
        status, d, _ = self.call('/api/brands/acme-roofing', {'handle': '@acmeroofing', 'url': 'acme.example', 'cta_slide': 'Follow Acme.', 'words': 'Acne -> Acme\nG A F -> GAF'})
        self.assertEqual(status, 200, d)
        self.assertEqual((self.brands()['acme-roofing']['handle'], self.brands()['acme-roofing']['words']), ('@acmeroofing', 'Acne -> Acme\nG A F -> GAF'))
        for path, body in (('/api/brands', {'name': 'Acme Roofing', 'accent': '#22D3EE'}), ('/api/brands', {'name': 'Dark', 'accent': '#000000'}), ('/api/brands', {'name': '', 'accent': '#22D3EE'}),
                           ('/api/brands/acme-roofing', {'words': 'no arrow'}), ('/api/brands/acme-roofing', {'accent': 'red'})):
            status, d, _ = self.call(path, body)
            self.assertEqual(status, 400, (path, body))
            self.assertIn('Nothing was saved', d['error'])
        self.assertEqual(self.call('/api/brands/nobody', {'handle': 'x'})[0], 404)
        self.assertEqual(self.call('/api/brands/..%2F..%2Fetc/activate', {})[0], 404)
        self.assertEqual(self.call('/api/brands', {'name': 'X Co', 'accent': '#22D3EE'}, token=False)[0], 403)
        status, d, _ = self.call('/api/brands/acme-roofing/logo', PNG, headers={'X-File-Name': 'logo.png', 'Content-Type': 'application/octet-stream'})
        self.assertEqual((status, d['logo']), (200, 'brand/acme-roofing/logo.png'), d)
        self.assertEqual(self.call('/public/brand/acme-roofing/logo.png')[1], PNG)
        self.assertEqual(self.call('/api/brands/acme-roofing/logo', b'<svg/>', headers={'X-File-Name': 'logo.svg', 'Content-Type': 'application/octet-stream'})[0], 400)
        status, d, _ = self.call('/api/brands/acme-roofing/activate', {})
        self.assertEqual((status, d['brands']['active'], d['brand']['name']), (200, 'acme-roofing', 'Acme Roofing'))
        self.call('/api/brands/first/activate', {})
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)

    def test_a_run_is_made_in_the_brand_picked_and_the_active_brand_comes_back(self):
        file = self.add_video()
        self.assertEqual(self.call('/api/start', {'file': file, 'name': 'bad', 'brand': 'nobody'})[0], 404)
        status, d, _ = self.call('/api/start', {'file': file, 'name': 'roof', 'brand': 'acme-roofing', 'shorts': 1})
        self.assertEqual((status, d['brand'], d['brand_name']), (202, 'acme-roofing', 'Acme Roofing'), d)
        self.wait(lambda: self.call('/api/state')[1]['jobs'][0]['state'] == 'done', 'run to finish')
        self.assertEqual(json.loads((self.root / 'seen-roof.json').read_text()), {'asked': 'acme-roofing', 'active': 'acme-roofing'})  # rendered as Acme
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE, 'afterwards the brand that was active is back, byte for byte')
        self.assertNotIn('--brand', ' '.join(self.ws.jobs[0]['cmd']))  # the brand travels with the job, not in the command
        runs = {r['name']: r for r in self.call('/api/state')[1]['runs']}
        self.assertEqual((runs['roof']['brand'], runs['roof']['brand_name']), ('acme-roofing', 'Acme Roofing'))
        status, d, _ = self.call('/api/start', {'file': file, 'name': 'roof', 'brand': 'first'})  # the same run again, as another brand
        self.assertEqual(status, 409)
        self.assertIn('already made for Acme Roofing', d['error'])
        status, d, _ = self.call('/api/start', {'file': file, 'name': 'plain'})  # no brand picked: the active one
        self.assertEqual((status, d['brand']), (202, 'first'))
        self.wait(lambda: (self.root / 'seen-plain.json').exists(), 'run to start')
        self.assertEqual(json.loads((self.root / 'seen-plain.json').read_text()), {'asked': 'first', 'active': 'first'})

    def test_a_run_carried_on_goes_back_to_its_own_brand(self):
        run = self.make_run('old')
        (run / 'work' / 'brand.json').write_text(json.dumps({'id': 'acme-roofing'}))
        job = {'id': 1, 'name': 'old', 'file': 'x.mp4', 'state': 'queued', 'queued': 0, 'cmd': [*self.ws.tools['run'], 'x.mp4', '--name=old'], 'options': {}}  # as "Make the final version" queues it: no brand given
        self.ws.jobs.append(job); self.ws.pending.put(job)
        self.wait(lambda: job['state'] == 'done', 'run to finish')
        self.assertEqual(json.loads((self.root / 'seen-old.json').read_text()), {'asked': 'acme-roofing', 'active': 'acme-roofing'})
        self.assertEqual((self.root / 'brand.config.json').read_text(), LIVE)

    def test_brands_cannot_change_while_a_video_is_being_made(self):
        (self.root / 'slow.py').write_text("import pathlib, sys, time\nwhile not (pathlib.Path.cwd() / 'go').exists(): time.sleep(0.02)\n")
        self.ws.tools['run'] = [sys.executable, str(self.root / 'slow.py')]
        self.call('/api/start', {'file': self.add_video(), 'name': 'slow', 'brand': 'acme-roofing'})
        self.wait(lambda: self.call('/api/state')[1]['jobs'][0]['state'] == 'running', 'run to start')
        self.assertTrue(self.call('/api/state')[1]['brands']['locked'])
        for path, body in (('/api/brands/first/activate', {}), ('/api/brands/acme-roofing', {'handle': '@x'}), ('/api/brands/acme-roofing/logo', PNG)):
            status, d, _ = self.call(path, body, headers={'X-File-Name': 'logo.png'})
            self.assertEqual(status, 409, path)
            self.assertIn('is being made right now', d['error'])
        self.assertEqual(self.call('/api/brands', {'name': 'New Co', 'accent': '#A3E635'})[0], 201)  # adding another is harmless
        (self.root / 'go').write_text('')
        self.wait(lambda: self.call('/api/state')[1]['jobs'][0]['state'] == 'done', 'run to finish')
        self.assertEqual(self.call('/api/brands/acme-roofing', {'handle': '@x'})[0], 200)

    def test_where_posts_go_and_connect_are_per_brand_and_never_show_a_key(self):
        first = white_label.owner(self.root)
        connection.save(token=KEY, location='loc-first', user='user-1', name='First location', brand=first, owner=first)
        connection.save(token='key-for-acme-secret-0002', location='loc-acme', user='user-2', name='Acme location', brand='acme-roofing', owner=first)
        (self.root / 'accounts.json').write_text(json.dumps(FOUND))
        status, d, _ = self.call('/api/accounts/find?brand=acme-roofing', {})
        self.assertEqual(status, 200, d)
        self.assertEqual(json.loads((self.root / 'given-env.json').read_text()), {'HIGHLEVEL_TOKEN': 'key-for-acme-secret-0002', 'HIGHLEVEL_LOCATION_ID': 'loc-acme', 'HIGHLEVEL_USER_ID': 'user-2'})
        self.assertEqual(self.call('/api/accounts?brand=acme-roofing', {'accounts': {'instagram': 'ig-222'}})[0], 200)
        self.assertEqual(self.call('/api/accounts', {'accounts': {'instagram': 'ig-111'}})[0], 400)  # the first brand has not listed its accounts: the other brand's list does not count
        self.call('/api/accounts/find', {})
        self.assertEqual(json.loads((self.root / 'given-env.json').read_text())['HIGHLEVEL_TOKEN'], KEY)
        self.assertEqual(self.call('/api/accounts', {'accounts': {'instagram': 'ig-111', 'facebook': 'fb-333'}})[0], 200)
        self.assertEqual(json.loads((self.root / 'social.accounts.json').read_text()), {'first': {'instagram': 'ig-111', 'facebook': 'fb-333'}, 'acme-roofing': {'instagram': 'ig-222'}})
        state = self.call('/api/state')[1]
        acme = self.call('/api/planner?brand=acme-roofing')[1]
        self.assertEqual((acme['brand'], acme['connection']['name'], acme['connection']['ending'], acme['connection']['location'], acme['chosen']), ('acme-roofing', 'Acme location', '0002', 'loc-acme', {'instagram': {'id': 'ig-222', 'name': 'acme_second'}}))
        self.assertEqual((state['planner']['connection']['name'], sorted(state['planner']['chosen'])), ('First location', ['facebook', 'instagram']))
        self.assertEqual([(b['connected'], b['accounts']) for b in state['brands']['list']], [(True, 2), (True, 1)])
        for text in (json.dumps(state), json.dumps(acme)):
            self.assertNotIn(KEY, text); self.assertNotIn('key-for-acme-secret-0002', text)
        self.assertEqual(self.call('/api/planner?brand=nobody')[0], 404)
        status, d, _ = self.call('/api/disconnect?brand=acme-roofing', {})
        self.assertEqual((status, d['connection']['connected']), (200, False))
        self.assertTrue(self.call('/api/state')[1]['planner']['connection']['connected'], 'the other brand stays connected')

    def test_send_uses_the_runs_brand_and_refuses_when_that_brand_is_not_set_up(self):
        first = white_label.owner(self.root)
        connection.save(token=KEY, location='loc-first', user='user-1', brand=first, owner=first)
        white_label.save_accounts({'instagram': 'ig-first'}, first, root=self.root)
        run = self.make_run('roof', approved=True)
        (run / 'work' / 'brand.json').write_text(json.dumps({'id': 'acme-roofing'}))
        status, d, _ = self.call('/api/runs/roof/send', {'mode': 'drafts'})
        self.assertEqual(status, 412)
        self.assertIn('Acme Roofing is not connected', d['error'])
        connection.save(token='key-for-acme-secret-0002', location='loc-acme', user='user-2', brand='acme-roofing', owner=first)
        status, d, _ = self.call('/api/runs/roof/send', {'mode': 'drafts'})
        self.assertEqual(status, 412)
        self.assertIn('No accounts are chosen for Acme Roofing', d['error'])
        self.assertFalse((self.root / 'calls.txt').exists(), 'nothing was started')
        white_label.save_accounts({'instagram': 'ig-acme'}, 'acme-roofing', root=self.root)
        status, d, _ = self.call('/api/runs/roof/send', {'mode': 'drafts'})
        self.assertEqual(status, 202, d)
        self.wait(lambda: self.ws.tasks[d['task']]['state'] != 'running', 'send to finish')
        self.assertEqual(json.loads((self.root / 'given-env.json').read_text()), {'HIGHLEVEL_TOKEN': 'key-for-acme-secret-0002', 'HIGHLEVEL_LOCATION_ID': 'loc-acme', 'HIGHLEVEL_USER_ID': 'user-2'})
        self.assertNotIn('key-for-acme-secret-0002', json.dumps(self.ws.tasks[d['task']]['lines']))
        (run / 'schedule.json').write_text(json.dumps({'approved': True, 'timezone': 'UTC', 'made_with': {'brand': 'first'}, 'posts': POSTS}))
        self.assertEqual(self.call('/api/runs/roof/send', {'mode': 'drafts'})[0], 409)  # the run's two records disagree

    def test_results_are_asked_for_one_brand(self):
        (self.root / 'envtool.py').write_text("import json, os, pathlib, sys\nwith open(pathlib.Path.cwd() / 'brands-seen.txt', 'a') as f: f.write(os.environ.get('LVVE_BRAND', '') + ' ' + sys.argv[1] + '\\n')\nprint('ok')\n")
        self.ws.tools['learn'] = [sys.executable, str(self.root / 'envtool.py')]
        run = self.make_run('roof')
        (run / 'work' / 'brand.json').write_text(json.dumps({'id': 'acme-roofing'}))
        self.assertEqual(self.call('/api/report?brand=acme-roofing', {})[1]['brand'], 'acme-roofing')
        self.assertEqual(self.call('/api/report', {})[1]['brand'], 'first')
        self.assertEqual(self.call('/api/report?brand=nobody', {})[0], 404)
        self.call('/api/runs/roof/results?platform=youtube', b'Title,Views\nx,1\n', headers={'Content-Type': 'text/csv'})
        self.assertEqual((self.root / 'brands-seen.txt').read_text().split('\n')[:4], ['acme-roofing report', 'first report', 'acme-roofing log', 'acme-roofing import'])

    def test_page_has_the_brands_panel_and_a_real_picker(self):
        text = self.call('/')[1].decode()
        for words in ('id="brands"', 'Add a brand', 'Make active', 'Words the captions get wrong', 'id="wherebrand"', 'id="resbrand"', 'Get my YouTube numbers'):
            self.assertIn(words, text)
        self.assertNotIn('<select id="brand" disabled', text)
        self.assertNotIn('highlevel', text.lower())
        self.assertNotIn('__TOKEN__', text)


if __name__ == '__main__':
    unittest.main()
