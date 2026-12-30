import contextlib, io, json, os, stat, sys, tempfile, unittest, urllib.error
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT
import connection, social_drafts

KEY = 'pit-0a1b2c3d-secret-key-9f8e'
NAMES = ('HIGHLEVEL_TOKEN', 'HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID')


def isolate(case, keyring=None):
    """Keep a test away from this computer's real connection: a temp folder for the saved file, no planner
    settings in the environment, and `import keyring` giving the stand-in (None means it is not installed)."""
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    folder = Path(tmp.name).resolve() / 'cfg'
    env = mock.patch.dict(os.environ, {'LVVE_CONFIG_DIR': str(folder)})
    env.start()
    case.addCleanup(env.stop)
    for name in (*NAMES, 'LVVE_NO_KEYRING'):
        os.environ.pop(name, None)
    mod = mock.patch.dict(sys.modules, {'keyring': keyring})
    mod.start()
    case.addCleanup(mod.stop)
    return folder


class FakeKeyring:
    """Stands in for the optional keyring package: a keychain that is a dict."""
    def __init__(self, broken=False):
        self.items, self.broken = {}, broken

    def get_password(self, service, name):
        if self.broken:
            raise RuntimeError('No keychain on this computer')
        return self.items.get((service, name))

    def set_password(self, service, name, value):
        self.items[(service, name)] = value

    def delete_password(self, service, name):
        del self.items[(service, name)]


class OnePerBrand(unittest.TestCase):
    """Each client is its own sub-account: its key and Location ID must never serve another brand."""
    def setUp(self):
        self.folder = isolate(self)

    def test_each_brand_reads_only_its_own_connection(self):
        connection.save(token=KEY, location='loc-first', user='user-first', brand='first', owner='first')  # saved before brands: stays at the top level
        connection.save(token='key-for-acme-0002', location='loc-acme', user='user-acme', name='Acme', brand='acme', owner='first')
        saved = json.loads((self.folder / 'connection.json').read_text())
        self.assertEqual((saved['location'], saved['brands']['acme']['location']), ('loc-first', 'loc-acme'))
        first, acme, none = (connection.load({}, b, 'first') for b in ('first', 'acme', 'maple'))
        self.assertEqual((first['token'], first['location'], first['brand']), (KEY, 'loc-first', 'first'))
        self.assertEqual((acme['token'], acme['location'], acme['user'], acme['name'], acme['brand']), ('key-for-acme-0002', 'loc-acme', 'user-acme', 'Acme', 'acme'))
        self.assertEqual((none['token'], none['location'], none['user'], none['brand']), ('', '', '', ''))  # a brand with nothing saved gets nothing, not a neighbour's key
        self.assertEqual(connection.env_for_subprocess({}, 'acme', 'first'),
                         {'HIGHLEVEL_TOKEN': 'key-for-acme-0002', 'HIGHLEVEL_LOCATION_ID': 'loc-acme', 'HIGHLEVEL_USER_ID': 'user-acme', 'LVVE_CONNECTION_BRAND': 'acme'})
        self.assertEqual(connection.env_for_subprocess({}, 'maple', 'first'), {})

    def test_the_environment_wins_for_every_brand(self):
        connection.save(token='key-for-acme-0002', location='loc-acme', user='user-acme', brand='acme', owner='first')
        got = connection.load({'HIGHLEVEL_TOKEN': 'env-token-0000', 'HIGHLEVEL_LOCATION_ID': 'loc-env', 'HIGHLEVEL_USER_ID': 'user-env'}, 'acme', 'first')
        self.assertEqual((got['token'], got['location'], got['user'], got['brand']), ('env-token-0000', 'loc-env', 'user-env', ''))
        env = connection.env_for_subprocess({'HIGHLEVEL_TOKEN': 'env-token-0000', 'HIGHLEVEL_LOCATION_ID': 'loc-env', 'HIGHLEVEL_USER_ID': 'user-env'}, 'maple', 'first')
        self.assertNotIn('LVVE_CONNECTION_BRAND', env)

    def test_forgetting_one_brand_keeps_the_others(self):
        connection.save(token=KEY, location='loc-first', brand='first', owner='first')
        connection.save(token='key-for-acme-0002', location='loc-acme', brand='acme', owner='first')
        connection.forget('acme', 'first')
        self.assertEqual(connection.load({}, 'acme', 'first')['token'], '')
        self.assertEqual(connection.load({}, 'first', 'first')['token'], KEY)
        connection.forget('first', 'first')
        self.assertFalse((self.folder / 'connection.json').exists())  # nothing left, so the file goes

    def test_a_keychain_keeps_one_item_per_brand(self):
        ring = FakeKeyring()
        with mock.patch.dict(sys.modules, {'keyring': ring}):
            connection.save(token=KEY, location='loc-first', brand='first', owner='first')
            connection.save(token='key-for-acme-0002', location='loc-acme', brand='acme', owner='first')
            self.assertEqual(sorted(name for _, name in ring.items), ['planner-key', 'planner-key:acme'])
            self.assertNotIn('key-for-acme-0002', (self.folder / 'connection.json').read_text())
            self.assertEqual((connection.load({}, 'acme', 'first')['token'], connection.load({}, 'first', 'first')['token']), ('key-for-acme-0002', KEY))

    def test_youtube_key_is_kept_like_the_planner_key_and_the_environment_wins(self):
        self.assertEqual(connection.youtube_key({}), {'key': '', 'source': None})
        self.assertEqual(connection.save_youtube_key('AIzaStandInKey0000000000000000'), 'file')
        self.assertEqual(connection.youtube_key({}), {'key': 'AIzaStandInKey0000000000000000', 'source': 'file'})
        self.assertEqual(connection.youtube_key({'YOUTUBE_API_KEY': 'env-key'}), {'key': 'env-key', 'source': 'environment'})
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE((self.folder / 'connection.json').stat().st_mode), 0o600)
        connection.save(token=KEY, location='loc-first', brand='first', owner='first')  # saving the planner key keeps the YouTube one
        self.assertEqual(connection.youtube_key({})['key'], 'AIzaStandInKey0000000000000000')
        connection.save_youtube_channel('@acme', 'acme'); connection.save_youtube_channel('@first', 'first')
        self.assertEqual((connection.youtube_channel('acme'), connection.youtube_channel('first'), connection.youtube_channel('maple')), ('@acme', '@first', ''))
        self.assertNotIn('AIzaStandInKey', '\n'.join(connection.status_lines({}, 'first')))
        ring = FakeKeyring()
        with mock.patch.dict(sys.modules, {'keyring': ring}):
            self.assertEqual(connection.save_youtube_key('AIzaStandInKey1111111111111111'), 'keychain')
            self.assertNotIn('AIzaStandInKey', (self.folder / 'connection.json').read_text())
            self.assertEqual(connection.youtube_key({}), {'key': 'AIzaStandInKey1111111111111111', 'source': 'keychain'})
            connection.save_youtube_key('')
            self.assertEqual(connection.youtube_key({})['key'], '')


class SavedInAFile(unittest.TestCase):
    def setUp(self):
        self.folder = isolate(self)

    def test_save_load_forget_round_trip(self):
        empty = connection.load({})
        self.assertEqual((empty['token'], empty['location'], empty['user']), ('', '', ''))
        self.assertEqual(empty['source'], {'token': None, 'location': None, 'user': None})
        self.assertEqual(connection.save(token=KEY, location='loc-9876', name='Acme Roofing'), 'file')
        got = connection.load({})
        self.assertEqual((got['token'], got['location'], got['user'], got['name']), (KEY, 'loc-9876', '', 'Acme Roofing'))
        self.assertEqual(got['source'], {'token': 'file', 'location': 'file', 'user': None})
        connection.save(user='user-5432', user_name='Jo Smith')  # what was saved before is kept
        got = connection.load({})
        self.assertEqual((got['token'], got['location'], got['user'], got['user_name']), (KEY, 'loc-9876', 'user-5432', 'Jo Smith'))
        connection.save(user='')  # an empty value clears it
        self.assertEqual(connection.load({})['user'], '')
        connection.forget()
        self.assertFalse(self.folder.exists())
        self.assertEqual(connection.load({})['source'], {'token': None, 'location': None, 'user': None})
        connection.forget()  # twice is fine

    def test_the_file_is_outside_the_project_and_private(self):
        connection.save(token=KEY, location='loc-9876')
        file = connection.config_file()
        self.assertEqual(file, self.folder / 'connection.json')
        self.assertNotIn(ROOT.resolve(), file.resolve().parents)
        self.assertEqual(sorted(f.name for f in self.folder.iterdir()), ['connection.json'])  # no leftover part file
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(self.folder.stat().st_mode), 0o700)
            connection.save(user='user-5432')  # saving again keeps it private
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)

    def test_nothing_is_ever_saved_inside_the_project(self):
        inside = ROOT / 'out' / 'test-connection-must-not-exist'
        with mock.patch.dict(os.environ, {'LVVE_CONFIG_DIR': str(inside)}):
            with self.assertRaises(RuntimeError):
                connection.save(token=KEY, location='loc-9876')
            self.assertFalse(inside.exists())

    def test_the_default_folder_is_the_users_own_settings_folder(self):
        os.environ.pop('LVVE_CONFIG_DIR')
        home = Path.home()
        with mock.patch.object(sys, 'platform', 'linux'), mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': '/x/cfg'}):
            self.assertEqual(connection.config_dir(), Path('/x/cfg/lead-venture-video-engine'))
        with mock.patch.object(sys, 'platform', 'linux'), mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': ''}):
            self.assertEqual(connection.config_dir(), home / '.config' / 'lead-venture-video-engine')
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(connection.config_dir(), home / 'Library' / 'Application Support' / 'lead-venture-video-engine')
        with mock.patch.object(sys, 'platform', 'win32'), mock.patch.dict(os.environ, {'APPDATA': '/roaming'}):
            self.assertEqual(connection.config_dir(), Path('/roaming') / 'lead-venture-video-engine')

    def test_the_environment_wins_value_by_value(self):
        connection.save(token=KEY, location='loc-saved', user='user-saved')
        got = connection.load({'HIGHLEVEL_TOKEN': 'env-token-0000', 'HIGHLEVEL_LOCATION_ID': '   '})  # blank is not set
        self.assertEqual((got['token'], got['location'], got['user']), ('env-token-0000', 'loc-saved', 'user-saved'))
        self.assertEqual(got['source'], {'token': 'environment', 'location': 'file', 'user': 'file'})

    def test_subprocess_environment_is_filled_but_never_overrides(self):
        connection.save(token=KEY, location='loc-saved', user='user-saved')
        base = {'PATH': '/bin', 'HIGHLEVEL_LOCATION_ID': 'loc-env'}
        env = connection.env_for_subprocess(base)
        whose = env.pop('LVVE_CONNECTION_BRAND')  # says whose saved connection was handed over, so the sender can refuse a mix-up
        self.assertEqual(whose, connection.load({})['brand'])
        self.assertEqual(env, {'PATH': '/bin', 'HIGHLEVEL_TOKEN': KEY, 'HIGHLEVEL_LOCATION_ID': 'loc-env', 'HIGHLEVEL_USER_ID': 'user-saved'})
        self.assertEqual(base, {'PATH': '/bin', 'HIGHLEVEL_LOCATION_ID': 'loc-env'})  # the caller's own is not changed
        connection.forget()
        self.assertEqual(connection.env_for_subprocess({'PATH': '/bin'}), {'PATH': '/bin'})

    def test_masked_shows_only_the_last_four(self):
        self.assertEqual(connection.masked(KEY), '9f8e')
        self.assertEqual(connection.masked('short'), '')  # too short to hide anything
        self.assertEqual(connection.masked(None), '')

    def test_a_damaged_file_reads_as_not_connected(self):
        self.folder.mkdir(parents=True)
        (self.folder / 'connection.json').write_text('{not json')
        self.assertEqual(connection.load({})['token'], '')
        (self.folder / 'connection.json').write_text(json.dumps(['a list']))
        self.assertEqual(connection.load({})['location'], '')


class SavedInTheKeychain(unittest.TestCase):
    def test_the_key_goes_to_the_keychain_and_only_the_ids_to_the_file(self):
        ring = FakeKeyring()
        folder = isolate(self, ring)
        self.assertEqual(connection.save(token=KEY, location='loc-9876', user='user-5432'), 'keychain')
        self.assertEqual(list(ring.items.values()), [KEY])
        text = (folder / 'connection.json').read_text()
        self.assertNotIn(KEY, text)
        self.assertEqual(json.loads(text), {'token_in': 'keychain', 'location': 'loc-9876', 'user': 'user-5432'})
        got = connection.load({})
        self.assertEqual((got['token'], got['source']), (KEY, {'token': 'keychain', 'location': 'file', 'user': 'file'}))
        self.assertEqual(connection.env_for_subprocess({})['HIGHLEVEL_TOKEN'], KEY)
        connection.forget()
        self.assertEqual((ring.items, folder.exists()), ({}, False))

    def test_a_keychain_that_does_not_work_falls_back_to_the_file(self):
        folder = isolate(self, FakeKeyring(broken=True))
        self.assertEqual(connection.save(token=KEY, location='loc-9876'), 'file')
        self.assertEqual(json.loads((folder / 'connection.json').read_text())['token'], KEY)
        self.assertEqual(connection.load({})['source']['token'], 'file')

    def test_the_keychain_can_be_turned_off(self):
        ring = FakeKeyring()
        isolate(self, ring)
        with mock.patch.dict(os.environ, {'LVVE_NO_KEYRING': '1'}):
            self.assertEqual(connection.save(token=KEY, location='loc-9876'), 'file')
        self.assertEqual(ring.items, {})


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.folder = isolate(self)

    def run_cli(self, *args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            connection.main(list(args))
        return said.getvalue()

    def test_status_says_where_each_value_comes_from_and_never_prints_the_key(self):
        out = self.run_cli('status')
        self.assertIn('Key: not set', out)
        connection.save(token=KEY, location='loc-9876', name='Acme Roofing')
        with mock.patch.dict(os.environ, {'HIGHLEVEL_USER_ID': 'user-env'}):
            out = self.run_cli('status')
        self.assertNotIn(KEY, out)
        self.assertIn('Key: set, ending 9f8e, from a private file on this computer', out)
        self.assertIn('Location ID: loc-9876, from a private file on this computer', out)
        self.assertIn('Posts go out as (user ID): user-env, from your environment', out)
        self.assertIn(str(self.folder / 'connection.json'), out)

    def test_set_asks_for_the_key_hidden_and_forget_removes_it(self):
        with mock.patch('getpass.getpass', return_value=' ' + KEY + ' ') as hidden, mock.patch('builtins.input', side_effect=['loc-9876', '']):
            out = self.run_cli('set')
        hidden.assert_called_once()
        self.assertNotIn(KEY, out)
        got = connection.load({})
        self.assertEqual((got['token'], got['location'], got['user']), (KEY, 'loc-9876', ''))
        self.assertIn('removed', self.run_cli('forget'))
        self.assertEqual(connection.load({})['token'], '')
        with mock.patch('getpass.getpass', return_value=''), mock.patch('builtins.input', side_effect=['loc-9876', '']), self.assertRaises(SystemExit):
            self.run_cli('set')
        self.assertFalse(self.folder.exists())


class Answer:
    """What urlopen gives back."""
    def __init__(self, data):
        self.data = json.dumps(data).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.data


def refuse(code, body='{"message":"secret detail from the server"}'):
    def opener(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, code, 'no', {}, io.BytesIO(body.encode()))
    return opener


class PlannerCalls(unittest.TestCase):
    """social_drafts with urlopen replaced: nothing here reaches the internet."""
    def setUp(self):
        isolate(self)
        self.asked = []

    def answer(self, data):
        def opener(req, timeout=None):
            self.asked.append(req)
            return Answer(data)
        return mock.patch.object(social_drafts.urllib.request, 'urlopen', opener)

    def test_the_command_line_uses_the_saved_connection_and_the_environment_wins(self):
        with self.assertRaises(SystemExit) as stop:
            social_drafts.env('HIGHLEVEL_TOKEN')
        self.assertIn('Connect', str(stop.exception))
        connection.save(token=KEY, location='loc-9876', user='user-5432')
        self.assertEqual([social_drafts.env(n) for n in NAMES], [KEY, 'loc-9876', 'user-5432'])
        with self.answer({'results': {'accounts': [{'platform': 'instagram', 'name': 'acme', 'id': 'ig-1'}]}}):
            self.assertEqual(social_drafts.connected_accounts(), [{'platform': 'instagram', 'name': 'acme', 'id': 'ig-1'}])
        req = self.asked[0]
        self.assertEqual((req.get_method(), req.full_url), ('GET', social_drafts.BASE + '/social-media-posting/loc-9876/accounts'))
        self.assertEqual((req.get_header('Authorization'), req.get_header('Version')), ('Bearer ' + KEY, social_drafts.VERSION))
        with mock.patch.dict(os.environ, {'HIGHLEVEL_TOKEN': 'env-token-0000'}):
            self.assertEqual(social_drafts.env('HIGHLEVEL_TOKEN'), 'env-token-0000')
        with self.assertRaises(SystemExit):
            social_drafts.env('SOMETHING_ELSE')

    def test_a_key_is_checked_before_anything_is_saved(self):
        with self.answer({'location': {'id': 'loc-9876', 'name': 'Acme Roofing'}}):
            self.assertEqual(social_drafts.check_connection(KEY, 'loc-9876'), 'Acme Roofing')
        req = self.asked[0]
        self.assertEqual((req.get_method(), req.full_url, req.data), ('GET', social_drafts.BASE + '/locations/loc-9876', None))
        self.assertEqual((req.get_header('Authorization'), req.get_header('Version')), ('Bearer ' + KEY, social_drafts.VERSION))
        self.assertFalse(connection.config_file().exists())  # the key given was used, nothing had to be saved first
        with self.answer({'id': 'loc-9876', 'name': 'Flat Answer'}):
            self.assertEqual(social_drafts.check_connection(KEY, 'loc-9876'), 'Flat Answer')
        with self.answer({'location': {'id': 'loc-9876'}}):
            self.assertEqual(social_drafts.check_connection(KEY, 'loc-9876'), '')
        with self.answer({}):
            social_drafts.check_connection(KEY, 'a/../b')
        self.assertEqual(self.asked[-1].full_url, social_drafts.BASE + '/locations/a%2F..%2Fb')  # an odd ID cannot change the address asked

    def test_refusals_become_plain_messages(self):
        want = {401: 'That key was not accepted', 403: 'That key cannot see this location: check the Location ID and that the key has the permissions listed',
                404: 'That location was not found', 400: 'That Location ID does not look right', 422: 'That Location ID does not look right',
                429: 'Too many tries', 500: 'Your social planner had a problem (500)'}
        for code, words in want.items():
            with mock.patch.object(social_drafts.urllib.request, 'urlopen', refuse(code)), self.assertRaises(social_drafts.Refused) as stop:
                social_drafts.check_connection(KEY, 'loc-9876')
            said = str(stop.exception)
            self.assertIn(words, said, code)
            self.assertEqual(stop.exception.status, code)
            self.assertNotIn(KEY, said)
            self.assertNotIn('secret detail', said)
            self.assertNotIn('highlevel', said.lower())
        def offline(req, timeout=None):
            raise urllib.error.URLError('no route')
        with mock.patch.object(social_drafts.urllib.request, 'urlopen', offline), self.assertRaises(social_drafts.Refused) as stop:
            social_drafts.check_connection(KEY, 'loc-9876')
        self.assertIn('could not be reached', str(stop.exception))
        self.assertIsNone(stop.exception.status)

    def test_team_users_come_back_as_id_name_email(self):
        users = [{'id': 'u-1', 'name': 'Jo Smith', 'email': 'jo@example.com', 'roles': {'type': 'account'}}, {'id': 'u-2', 'firstName': 'Sam', 'lastName': 'Lee', 'email': 'sam@example.com'},
                 {'id': 'u-3', 'email': 'only@example.com'}, {'id': 'u-4', 'name': 'Gone', 'deleted': True}, {'name': 'no id'}, 'junk']
        with self.answer({'users': users}):
            got = social_drafts.team_users('loc 9876', KEY)
        self.assertEqual(got, [{'id': 'u-1', 'name': 'Jo Smith', 'email': 'jo@example.com'}, {'id': 'u-2', 'name': 'Sam Lee', 'email': 'sam@example.com'}, {'id': 'u-3', 'name': 'only@example.com', 'email': 'only@example.com'}])
        req = self.asked[0]
        self.assertEqual((req.get_method(), req.full_url), ('GET', social_drafts.BASE + '/users/?locationId=loc%209876'))
        self.assertEqual(req.get_header('Authorization'), 'Bearer ' + KEY)
        with self.answer({}):
            self.assertEqual(social_drafts.team_users('loc-9876', KEY), [])
        with mock.patch.object(social_drafts.urllib.request, 'urlopen', refuse(403)), self.assertRaises(social_drafts.Refused) as stop:
            social_drafts.team_users('loc-9876', KEY)
        self.assertIn('users.readonly', str(stop.exception))

    def test_the_old_refusal_text_still_stops_the_command_line(self):
        with mock.patch.dict(os.environ, {'HIGHLEVEL_TOKEN': 'env-token-0000'}), mock.patch.object(social_drafts.urllib.request, 'urlopen', refuse(401)), self.assertRaises(SystemExit) as stop:
            social_drafts.call('GET', '/social-media-posting/loc/accounts')
        self.assertIn('HighLevel refused the request (401)', str(stop.exception))


if __name__ == '__main__':
    unittest.main()
