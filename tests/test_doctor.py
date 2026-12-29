import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import doctor  # noqa: E402


class Doctor(unittest.TestCase):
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
