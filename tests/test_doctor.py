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


if __name__ == '__main__':
    unittest.main()
