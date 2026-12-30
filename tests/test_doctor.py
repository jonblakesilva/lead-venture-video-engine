import contextlib, io, json, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import connection, doctor  # noqa: E402
from test_connection import KEY, isolate  # noqa: E402


class Doctor(unittest.TestCase):
    def setUp(self):
        isolate(self)  # never this computer's real connection

    def test_empty_folder_lists_fixes_and_never_shows_secrets(self):
        root = Path(tempfile.mkdtemp())
        rows = doctor.checks(root, {'HIGHLEVEL_TOKEN': 'secret-value-123'})
        by = {r['name']: r for r in rows}
        self.assertFalse(by['Brand file']['ok'])
        self.assertIn('white_label.py', by['Brand file']['fix'])
        self.assertTrue(by['HIGHLEVEL_TOKEN is set']['ok'])
        self.assertFalse(by['HIGHLEVEL_USER_ID is set']['ok'])
        self.assertNotIn('secret-value-123', json.dumps(rows))
        self.assertTrue(all(r['fix'] for r in rows if not r['ok']), 'every problem says how to fix it')
        self.assertFalse(any(r['needed'] for r in rows if r['group'] == 'Send to your social planner'), 'sending never blocks making videos')

    def test_sending_settings_say_where_they_come_from_and_never_show_the_key(self):
        root = Path(tempfile.mkdtemp())
        by = {r['name']: r for r in doctor.checks(root, {})}
        self.assertEqual([(by[f'{n} is set']['ok'], by[f'{n} is set']['fix']) for n in doctor.SETTINGS], [(False, 'Open the app and use "Connect", or see docs/CONNECT.md')] * 3)
        connection.save(token=KEY, location='loc-9876')  # connected in the app
        rows = doctor.checks(root, {'HIGHLEVEL_USER_ID': 'user-env'})
        by = {r['name']: r for r in rows}
        self.assertEqual([(by[f'{n} is set']['ok'], by[f'{n} is set']['note']) for n in doctor.SETTINGS],
                         [(True, 'from a private file on this computer'), (True, 'from a private file on this computer'), (True, 'from your environment')])
        self.assertNotIn(KEY, json.dumps(rows))
        said = io.StringIO()
        with mock.patch.object(doctor, 'checks', lambda: rows), contextlib.redirect_stdout(said):
            doctor.main([])
        self.assertIn('OK   HIGHLEVEL_TOKEN is set (from a private file on this computer)', said.getvalue())
        self.assertNotIn(KEY, said.getvalue())

    def test_ready_folder(self):
        root = Path(tempfile.mkdtemp())
        (root / 'public' / 'brand').mkdir(parents=True)
        (root / 'public' / 'brand' / 'logo.webp').write_bytes(b'x')
        (root / 'brand.config.json').write_text(json.dumps({'name': 'Acme', 'logo': 'brand/logo.webp', 'handle': '@acme'}))
        (root / 'social.accounts.json').write_text(json.dumps({'instagram': 'acme'}))
        by = {r['name']: r for r in doctor.checks(root, {k: 'x' for k in doctor.SETTINGS})}
        for name in ('Brand file', 'Logo', 'Handle for the follow button', 'Accounts chosen', 'HIGHLEVEL_LOCATION_ID is set'):
            self.assertTrue(by[name]['ok'], name)


class DoctorBrandsAndYoutube(unittest.TestCase):
    def setUp(self):
        isolate(self)

    def test_youtube_key_is_an_optional_extra_and_never_shown(self):
        root = Path(tempfile.mkdtemp())
        by = {r['name']: r for r in doctor.checks(root, {})}
        row = by['YouTube numbers without an export file']
        self.assertEqual((row['ok'], row['needed'], row['group']), (False, False, 'Extras'))
        self.assertIn('connection.py youtube', row['fix'])
        rows = doctor.checks(root, {'YOUTUBE_API_KEY': 'AIzaSecretKey000000000000'})
        by = {r['name']: r for r in rows}
        self.assertEqual((by['YouTube numbers without an export file']['ok'], by['YouTube numbers without an export file']['note']), (True, 'key from your environment'))
        self.assertNotIn('AIzaSecretKey', json.dumps(rows))

    def test_accounts_and_connection_are_the_active_brands_own(self):
        root = Path(tempfile.mkdtemp())
        (root / 'brand.config.json').write_text(json.dumps({'id': 'acme', 'name': 'Acme'}))
        (root / 'social.accounts.json').write_text(json.dumps({'other': {'instagram': 'ig-other'}}))  # only another brand has accounts
        connection.save(token=KEY, location='loc-other', brand='other', owner='acme')
        by = {r['name']: r for r in doctor.checks(root, {})}
        self.assertFalse(by['Accounts chosen']['ok'])
        self.assertFalse(by['HIGHLEVEL_TOKEN is set']['ok'])
        (root / 'social.accounts.json').write_text(json.dumps({'other': {'instagram': 'ig-other'}, 'acme': {'instagram': 'ig-acme'}}))
        self.assertTrue({r['name']: r for r in doctor.checks(root, {})}['Accounts chosen']['ok'])


if __name__ == '__main__':
    unittest.main()
