"""YouTube numbers without an export file. Every request here is a stand-in: nothing reaches the internet."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest, urllib.error, urllib.parse
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT
import connection, learn, results_youtube as yt, white_label
from test_app import AppCase
from test_connection import isolate

KEY = 'AIzaStandInKey-not-real-0000000000000'
CHANNEL = 'UC' + 'a' * 22
MINE = white_label.active_id()  # the brand whose results are the plain learn/ folder here


def video(vid, title, views='1500', likes='40', comments='3', description='', duration='PT42S'):
    stats = {k: v for k, v in (('viewCount', views), ('likeCount', likes), ('commentCount', comments)) if v is not None}
    return {'id': vid, 'snippet': {'title': title, 'description': description, 'publishedAt': '2031-01-07T17:15:00Z'}, 'statistics': stats, 'contentDetails': {'duration': duration}}


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeYouTube:
    """Stands in for urlopen. Answers the three kinds of request from what it was given, and remembers what was asked."""
    def __init__(self, videos, handle='@acme', fail=None):
        self.videos, self.handle, self.fail, self.asked = videos, handle, fail or {}, []

    def __call__(self, req, timeout=None):
        url = urllib.parse.urlparse(req.full_url)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        kind = url.path.rsplit('/', 1)[-1]
        self.asked.append((kind, q))
        assert url.netloc == 'www.googleapis.com' and q.pop('key') == KEY
        if kind in self.fail:
            code, body = self.fail[kind]
            raise urllib.error.HTTPError(req.full_url, code, 'refused', {}, io.BytesIO(json.dumps(body).encode()))
        if kind == 'channels':
            hit = q.get('forHandle') == self.handle or q.get('id') == CHANNEL
            return Answer(json.dumps({'items': [{'id': CHANNEL, 'contentDetails': {'relatedPlaylists': {'uploads': 'UU-uploads'}}}] if hit else []}).encode())
        if kind == 'playlistItems':
            start = int(q.get('pageToken') or 0)
            page = self.videos[start:start + int(q['maxResults'])]
            more = start + len(page) < len(self.videos)
            return Answer(json.dumps({'items': [{'contentDetails': {'videoId': v['id']}} for v in page], **({'nextPageToken': str(start + len(page))} if more else {})}).encode())
        ids = q['id'].split(',')
        return Answer(json.dumps({'items': [v for v in self.videos if v['id'] in ids]}).encode())


def error(reason, message='', status=''):
    return {'error': {'code': 0, 'message': message, 'errors': [{'reason': reason}], 'status': status}}


class Case(unittest.TestCase):
    def setUp(self):
        isolate(self)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.old = learn.HOME, learn.BRAND, learn.BRAND_ROOT
        learn.HOME = self.tmp / 'learn'
        learn.use_brand(None)
        self.addCleanup(self.restore)
        learn.append('posts.jsonl', [
            {'run': 'r1', 'post': 'short-01', 'title': 'Most marketing companies do it backwards', 'text': 'Most marketing companies do it backwards. They start with ads.', 'platforms': ['youtube'], 'kind': 'short'},
            {'run': 'r1', 'post': 'short-02', 'title': '', 'text': 'Speed to lead wins the work every single time you answer first.', 'platforms': ['youtube'], 'kind': 'short'}])

    def restore(self):
        learn.HOME = self.old[0]
        learn.use_brand(self.old[1], self.old[2])

    def web(self, fake):
        return mock.patch.object(yt.urllib.request, 'urlopen', fake)


class Fetch(Case):
    def test_reads_the_channels_recent_videos_with_three_requests(self):
        fake = FakeYouTube([video('v1', 'Most marketing companies do it backwards'), video('v2', 'Roof tour', views='90', likes=None, comments=None, duration='PT1H2M3S')])
        with self.web(fake):
            got = yt.fetch('@acme', KEY, cache=self.tmp / 'cache')
        self.assertEqual([k for k, _ in fake.asked], ['channels', 'playlistItems', 'videos'])
        self.assertEqual(fake.asked[0][1], {'part': 'contentDetails', 'forHandle': '@acme'})
        self.assertEqual(fake.asked[2][1]['part'], 'statistics,snippet,contentDetails')
        self.assertEqual(got[0], {'id': 'v1', 'title': 'Most marketing companies do it backwards', 'description': '', 'published': '2031-01-07T17:15:00Z', 'seconds': 42, 'views': 1500, 'likes': 40, 'comments': 3})
        self.assertEqual((got[1]['views'], got[1]['likes'], got[1]['comments'], got[1]['seconds']), (90, None, None, 3723))  # hidden likes stay unknown, never a guess

    def test_handle_id_and_address_all_work(self):
        for typed, want in (('@acme', ('handle', '@acme')), ('acme', ('handle', '@acme')), (CHANNEL, ('id', CHANNEL)), ('https://www.youtube.com/@acme/videos', ('handle', '@acme')), (f'https://youtube.com/channel/{CHANNEL}', ('id', CHANNEL))):
            self.assertEqual(yt.parse_channel(typed), want)
        for bad in ('', 'a b', '@x', 'https://example.com/?q=1', '@' + 'x' * 40):
            with self.assertRaises(yt.Problem) as stop:
                yt.parse_channel(bad)
            self.assertEqual(stop.exception.kind, 'channel')
        fake = FakeYouTube([video('v1', 'A title that is long enough')])
        with self.web(fake):
            yt.fetch(CHANNEL, KEY, cache=None)
        self.assertEqual(fake.asked[0][1], {'part': 'contentDetails', 'id': CHANNEL})

    def test_answers_are_kept_for_an_hour_and_the_key_is_never_on_disk(self):
        fake = FakeYouTube([video('v1', 'Most marketing companies do it backwards')])
        cache = self.tmp / 'cache'
        with self.web(fake):
            first = yt.fetch('@acme', KEY, cache=cache, now=1000)
            for f in cache.iterdir():
                os.utime(f, (1000, 1000))
            again = yt.fetch('@acme', KEY, cache=cache, now=1000 + 3599)
            self.assertEqual((first, len(fake.asked)), (again, 3))  # the second go asked YouTube nothing
            yt.fetch('@acme', KEY, cache=cache, now=1000 + 3601)
            self.assertEqual(len(fake.asked), 6)  # an hour on, it asks again
            yt.fetch('@acme', KEY, cache=cache, keep=0)
            self.assertEqual(len(fake.asked), 9)  # --fresh asks again even within the hour
        kept = [f.read_text() + f.name for f in cache.iterdir()]
        self.assertEqual(len(kept), 3)
        self.assertNotIn(KEY, ''.join(kept))

    def test_more_than_fifty_videos_are_read_in_pages_up_to_the_limit(self):
        fake = FakeYouTube([video(f'v{i}', f'Video number {i} about roofs') for i in range(130)])
        with self.web(fake):
            got = yt.fetch('@acme', KEY, limit=120, cache=None)
        self.assertEqual(([v['id'] for v in got], [k for k, _ in fake.asked]), ([f'v{i}' for i in range(120)], ['channels', 'playlistItems', 'playlistItems', 'playlistItems', 'videos', 'videos', 'videos']))
        with self.web(fake):
            self.assertEqual(len(yt.fetch('@acme', KEY, cache=None)), 50)  # the usual: the 50 newest

    def test_plain_errors_for_every_way_it_can_go_wrong(self):
        cases = (({'channels': (400, error('badRequest', 'API key not valid. Please pass a valid API key.', 'INVALID_ARGUMENT'))}, 'key', 'was not accepted'),
                 ({'channels': (403, error('quotaExceeded', 'The request cannot be completed because you have exceeded your quota.'))}, 'quota', 'used up its requests for today'),
                 ({'videos': (403, error('rateLimitExceeded'))}, 'quota', 'used up'),
                 ({'channels': (403, error('accessNotConfigured', 'YouTube Data API v3 has not been used in project 123 before or it is disabled.'))}, 'setup', 'not turned on'),
                 ({'channels': (403, error('forbidden', 'Requests to this API youtube method are blocked.', 'PERMISSION_DENIED'))}, 'setup', 'restricted'),
                 ({'channels': (403, error('forbidden'))}, 'key', 'did not accept this key'),
                 ({'playlistItems': (404, error('playlistNotFound'))}, 'channel', 'not found'),
                 ({'channels': (500, error('backendError'))}, 'other', 'had a problem (500)'))
        for fail, kind, words in cases:
            with self.web(FakeYouTube([video('v1', 'x')], fail=fail)), self.assertRaises(yt.Problem) as stop:
                yt.fetch('@acme', KEY, cache=None)
            self.assertEqual(stop.exception.kind, kind, fail)
            self.assertIn(words, str(stop.exception))
            self.assertNotIn(KEY, str(stop.exception))
            self.assertNotIn('project 123', str(stop.exception))  # nothing from the answer itself is repeated
        with self.web(FakeYouTube([], handle='@other')), self.assertRaises(yt.Problem) as stop:
            yt.fetch('@acme', KEY, cache=None)
        self.assertEqual((stop.exception.kind, 'No YouTube channel was found for @acme' in str(stop.exception)), ('channel', True))
        def offline(req, timeout=None):
            raise urllib.error.URLError('no route')
        with self.web(offline), self.assertRaises(yt.Problem) as stop:
            yt.fetch('@acme', KEY, cache=None)
        self.assertEqual(stop.exception.kind, 'network')
        with self.web(lambda req, timeout=None: Answer(b'<html>not json')), self.assertRaises(yt.Problem) as stop:
            yt.fetch('@acme', KEY, cache=None)
        self.assertEqual(stop.exception.kind, 'network')
        never = mock.Mock()
        for bad in ('', 'short', 'has spaces in it and is long enough'):
            with self.web(never), self.assertRaises(yt.Problem) as stop:
                yt.fetch('@acme', bad, cache=None)
            self.assertEqual(stop.exception.kind, 'key')
        never.assert_not_called()


class Record(Case):
    VIDEOS = [{'id': 'v1', 'title': 'Most marketing companies do it backwards', 'description': '', 'views': 1500, 'likes': 40, 'comments': 3},
              {'id': 'v2', 'title': 'My new short', 'description': 'Speed to lead wins the work every single time you answer first. Call us.', 'views': 800, 'likes': None, 'comments': None},
              {'id': 'v3', 'title': 'A video made somewhere else entirely', 'description': 'Nothing to do with a post made here', 'views': 99999, 'likes': 5, 'comments': 5},
              {'id': 'v4', 'title': 'Most marketing companies do it backwards', 'description': 'an older upload', 'views': 7, 'likes': 0, 'comments': 0},
              {'id': 'v5', 'title': 'Speed to lead wins the work every single time', 'description': '', 'views': None, 'likes': 1, 'comments': 1}]

    def test_numbers_are_matched_and_added_exactly_as_an_export_file_is(self):
        out = yt.record(self.VIDEOS[:3])
        self.assertEqual((out['videos'], out['matched'], out['unmatched'], out['hidden_likes']), (3, 2, ['A video made somewhere else entirely'], 1))
        saved = learn.rows('results.jsonl')
        self.assertEqual([{k: r[k] for k in ('run', 'post', 'platform', 'views', 'likes', 'comments', 'shares', 'saves', 'watch')} for r in saved],
                         [{'run': 'r1', 'post': 'short-01', 'platform': 'youtube', 'views': 1500, 'likes': 40, 'comments': 3, 'shares': 0, 'saves': 0, 'watch': None},
                          {'run': 'r1', 'post': 'short-02', 'platform': 'youtube', 'views': 800, 'likes': 0, 'comments': 0, 'shares': 0, 'saves': 0, 'watch': None}])
        csv = self.tmp / 'export.csv'  # the same rows an export file gives
        csv.write_text('Video title,Views,Likes,Comments\nMost marketing companies do it backwards,1500,40,3\n')
        with contextlib.redirect_stdout(io.StringIO()):
            from_file = learn.import_csv(csv, 'youtube')[0]
        self.assertEqual({k: v for k, v in from_file.items() if k != 'recorded_at'}, {k: v for k, v in saved[0].items() if k != 'recorded_at'})
        self.assertEqual(set(from_file), set(saved[0]))

    def test_nothing_is_made_up(self):
        out = yt.record(self.VIDEOS)
        self.assertEqual((out['matched'], out['repeats'], out['no_views']), (2, 1, 1))  # the older upload and the video with no view count are left out
        self.assertEqual(sorted(r['views'] for r in learn.rows('results.jsonl')), [800, 1500])  # only numbers YouTube gave
        lines = '\n'.join(yt.summary(out))
        for words in ('Read 5 videos from YouTube. 2 posts matched', '1 video did not match', '1 older upload', 'recorded as 0', 'no view count', 'Watch time and retention are not in these numbers'):
            self.assertIn(words, lines)

    def test_a_dry_run_adds_nothing_and_no_match_says_why(self):
        out = yt.record(self.VIDEOS[:2], write=False)
        self.assertEqual((out['matched'], learn.rows('results.jsonl')), (2, []))
        self.assertIn('nothing was added', yt.summary(out, dry=True)[0])
        out = yt.record(self.VIDEOS[2:3])
        self.assertEqual((out['matched'], learn.rows('results.jsonl')), (0, []))
        self.assertIn('None of these videos match a post made here', '\n'.join(yt.summary(out)))

    def test_each_brands_numbers_go_to_its_own_results(self):
        other = learn.HOME / 'brands' / 'acme-roofing'
        self.assertEqual(learn.home('acme-roofing'), other)
        learn.append('posts.jsonl', [{'run': 'a1', 'post': 'short-01', 'title': 'A video made somewhere else entirely', 'text': '', 'platforms': ['youtube']}], 'acme-roofing')
        out = yt.record(self.VIDEOS[:3], 'acme-roofing')
        self.assertEqual((out['matched'], [r['run'] for r in learn.rows('results.jsonl')]), (1, ['a1']))  # only the post this brand made
        self.assertTrue((other / 'results.jsonl').is_file())
        self.assertFalse((learn.HOME / 'results.jsonl').exists(), "the first brand's results are untouched")


class CommandLine(Case):
    def run_main(self, *args, fake=None):
        said = io.StringIO()
        fake = fake or FakeYouTube([video('v1', 'Most marketing companies do it backwards'), video('v9', 'Something else entirely here')])
        with self.web(fake), mock.patch.object(yt, 'CACHE', self.tmp / 'cache'), contextlib.redirect_stdout(said):
            code = yt.main(list(args))
        return code, said.getvalue()

    def test_channel_flag_fetches_matches_and_remembers_the_channel(self):
        connection.save_youtube_key(KEY)
        code, out = self.run_main('--channel', '@acme', '--brand', MINE)
        self.assertEqual(code, 0)
        self.assertIn('Read 2 videos from YouTube. 1 post matched and got fresh numbers.', out)
        self.assertIn('r1 short-01: 1500 views, 40 likes, 3 comments', out)
        self.assertIn('Watch time and retention are not in these numbers', out)
        self.assertNotIn(KEY, out)
        self.assertEqual(connection.youtube_channel(MINE), '@acme')
        code, out = self.run_main('--brand', MINE, '--json')  # the saved channel is used
        self.assertEqual((code, json.loads(out)['matched'], json.loads(out)['videos'], json.loads(out)['unmatched']), (0, 1, 2, 1))

    def test_the_environment_key_wins_and_a_dry_run_saves_nothing(self):
        connection.save_youtube_key('AIzaSavedKeyThatIsNotUsed000000000')
        with mock.patch.dict(os.environ, {'YOUTUBE_API_KEY': KEY}):  # the stand-in refuses any other key
            code, out = self.run_main('--channel', '@acme', '--brand', MINE, '--dry-run')
        self.assertIn('nothing was added', out)
        self.assertEqual((learn.rows('results.jsonl'), connection.youtube_channel(MINE)), ([], ''))

    def test_problems_are_plain_and_come_back_as_data_for_the_app(self):
        with self.assertRaises(yt.Problem) as stop:  # no key at all
            self.run_main('--channel', '@acme', '--brand', MINE)
        self.assertIn('There is no YouTube key yet', str(stop.exception))
        connection.save_youtube_key(KEY)
        with self.assertRaises(yt.Problem) as stop:  # no channel given or saved
            self.run_main('--brand', MINE)
        self.assertIn('Say which channel', str(stop.exception))
        code, out = self.run_main('--channel', '@acme', '--brand', MINE, '--json', fake=FakeYouTube([], fail={'channels': (403, error('quotaExceeded'))}))
        self.assertEqual((code, json.loads(out)['kind']), (1, 'quota'))
        self.assertEqual(connection.youtube_channel(MINE), '')

    def test_help_says_what_is_not_available(self):
        self.assertIn('retention', yt.__doc__)
        self.assertIn('--channel @yourhandle', yt.__doc__)


TOOL = r'''
import json, os, pathlib, sys
(pathlib.Path.cwd() / 'yt-call.json').write_text(json.dumps({'argv': sys.argv[1:], 'brand': os.environ.get('LVVE_BRAND'), 'key': os.environ.get('YOUTUBE_API_KEY')}))
mode = (pathlib.Path.cwd() / 'yt-mode.txt').read_text() if (pathlib.Path.cwd() / 'yt-mode.txt').exists() else 'ok'
if mode == 'ok':
    print(json.dumps({'videos': 12, 'matched': 4, 'unmatched': 8, 'lines': ['Read 12 videos from YouTube. 4 posts matched and got fresh numbers.', 'key seen: ' + os.environ.get('YOUTUBE_API_KEY', '')]}))
else:
    print(json.dumps({'error': 'It went wrong for ' + os.environ.get('YOUTUBE_API_KEY', ''), 'kind': mode}))
    sys.exit(1)
'''


class InTheApp(AppCase):
    environ = {}

    def setUp(self):
        super().setUp()
        (self.root / 'yt_tool.py').write_text(TOOL)
        self.ws.tools['youtube'] = [sys.executable, str(self.root / 'yt_tool.py')]

    def test_button_runs_it_for_one_brand_and_says_how_many_matched(self):
        self.assertEqual(self.call('/api/state')[1]['youtube'], {'key': False, 'stored': None, 'channels': {'acme': '', 'other': ''}})
        self.assertEqual(self.call('/api/results/youtube', {'channel': '@acme'})[0], 412)  # no key yet
        for bad in ({'channel': '@acme', 'key': 'too short'}, {'channel': '@acme', 'key': 'has spaces ' + KEY}, {'channel': 'a b', 'key': KEY}, {'channel': '', 'key': KEY}, []):
            self.assertEqual(self.call('/api/results/youtube', bad)[0], 400, bad)
        self.assertFalse((self.root / 'yt-call.json').exists())
        self.assertEqual(self.call('/api/results/youtube', {'channel': '@acme', 'key': KEY}, token=False)[0], 403)
        status, d, _ = self.call('/api/results/youtube', {'channel': '@acme', 'key': KEY, 'brand': 'other'})
        self.assertEqual((status, d['ok'], d['matched'], d['videos']), (200, True, 4, 12), d)
        self.assertEqual(json.loads((self.root / 'yt-call.json').read_text()), {'argv': ['--brand', 'other', '--channel', '@acme', '--json'], 'brand': 'other', 'key': KEY})
        self.assertEqual(d['lines'], ['Read 12 videos from YouTube. 4 posts matched and got fresh numbers.', 'Key seen: [hidden]'])
        self.assertEqual((d['youtube']['key'], d['youtube']['stored']), (True, 'file'))  # it worked, so it was kept
        self.assertEqual(connection.youtube_key({})['key'], KEY)
        self.assertNotIn(KEY, json.dumps(self.call('/api/state')[1]))
        status, d, _ = self.call('/api/results/youtube', {'channel': '@acme'})  # next time no key is typed
        self.assertEqual((status, d['matched'], json.loads((self.root / 'yt-call.json').read_text())['brand']), (200, 4, 'acme'))
        self.assertEqual(self.call('/api/results/youtube', {'channel': '@acme', 'brand': 'nobody'})[0], 404)

    def test_a_key_that_does_not_work_is_not_kept_and_problems_are_plain(self):
        (self.root / 'yt-mode.txt').write_text('key')
        status, d, _ = self.call('/api/results/youtube', {'channel': '@acme', 'key': KEY})
        self.assertEqual((status, d['ok'], d['matched']), (200, False, 0))
        self.assertEqual(d['lines'], ['It went wrong for [hidden] Nothing was saved.'])
        self.assertEqual(connection.youtube_key({})['key'], '')
        (self.root / 'yt-mode.txt').write_text('channel')  # the key was fine, the channel was not: the key is kept
        status, d, _ = self.call('/api/results/youtube', {'channel': '@nope', 'key': KEY})
        self.assertEqual((d['ok'], d['lines'], d['youtube']['key']), (False, ['It went wrong for [hidden]'], True))
        status, d, _ = self.call('/api/results/youtube/forget', {})
        self.assertEqual((status, d['youtube']['key'], connection.youtube_key({})['key']), (200, False, ''))

    def test_a_key_from_the_environment_is_used_and_cannot_be_changed_here(self):
        self.ws.environ['YOUTUBE_API_KEY'] = KEY
        self.assertEqual(self.call('/api/state')[1]['youtube']['stored'], 'environment')
        self.assertEqual(self.call('/api/results/youtube', {'channel': '@acme', 'key': 'AIzaAnotherKey0000000000000000'})[0], 409)
        self.assertEqual(self.call('/api/results/youtube/forget', {})[0], 409)
        status, d, _ = self.call('/api/results/youtube', {'channel': '@acme'})
        self.assertEqual((status, d['ok'], json.loads((self.root / 'yt-call.json').read_text())['key']), (200, True, KEY))
        self.assertEqual(connection.youtube_key({})['key'], '')  # never copied into the saved file

    def test_page_asks_for_the_key_in_a_hidden_field_and_says_what_is_not_public(self):
        text = self.call('/')[1].decode()
        for words in ('Get my YouTube numbers', "type:'password',id:'ytkey'", 'How long people watched is not public', 'docs/CONNECT.md'):
            self.assertIn(words, text)


if __name__ == '__main__':
    unittest.main()
