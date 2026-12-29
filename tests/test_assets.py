import contextlib, io, json, shutil, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import assets, support  # noqa: E402
from helpers import HAS_FFMPEG, make_video  # noqa: E402


class AssetLibrary(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / 'site'
        self.src.mkdir()
        for name, color in (('booked-calendar-december.png', 'navy'), ('crm-pipeline-stages.jpg', 'gray'), ('client-roofing-site.png', 'white'), ('tiny.png', 'red')):
            Image.new('RGB', (40, 40) if name == 'tiny.png' else (2600, 900), color).save(self.src / name)
        self.old = assets.ROOT, assets.LIB, assets.MANIFEST
        assets.ROOT = self.tmp
        assets.LIB = self.tmp / 'public' / 'library'
        assets.MANIFEST = assets.LIB / 'library.json'
        self.config = self.tmp / 'sources.json'
        self.config.write_text(json.dumps({'folders': [
            {'path': str(self.src), 'group': 'platform', 'skip': ['client-*'], 'source': 'my site', 'license': 'Owned by me', 'approved': True},
            {'path': str(self.src), 'group': 'client-websites', 'match': 'client-*', 'source': 'my site'}]}))

    def tearDown(self):
        assets.ROOT, assets.LIB, assets.MANIFEST = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def quiet(self, config=None):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            items = assets.sync(config or self.config)
        return items, said.getvalue()

    def files(self):
        return sorted(f.relative_to(assets.LIB).as_posix() for f in assets.LIB.rglob('*') if f.is_file() and f.name != 'library.json')

    def test_a_stopped_sync_carries_on_without_copies(self):
        real, calls = assets.tags_for, []
        def stop_on_second(*a, **k):
            calls.append(1)
            if len(calls) == 2:
                raise KeyboardInterrupt
            return real(*a, **k)
        with mock.patch.object(assets, 'tags_for', stop_on_second), self.assertRaises(KeyboardInterrupt):
            self.quiet()
        self.assertEqual(len(assets.load()), 1, 'the item finished before the stop is already in the list')
        self.assertEqual(len(self.files()), 2, 'the second picture was written but never listed')
        items, _ = self.quiet()
        self.assertEqual(len(items), 3)
        self.assertEqual(self.files(), sorted(i['path'].removeprefix('library/') for i in items), 'no leftover file and no "-2" copy')

    def test_same_name_different_picture_keeps_both(self):
        from PIL import Image
        other = self.tmp / 'other'; other.mkdir()
        Image.new('RGB', (1200, 900), 'green').save(other / 'crm-pipeline-stages.png')
        self.config.write_text(json.dumps({'folders': [{'path': str(self.src), 'group': 'platform', 'match': 'crm-*'}, {'path': str(other), 'group': 'platform'}, {'path': str(self.tmp / 'gone'), 'group': 'platform'}]}))
        items, said = self.quiet()
        self.assertEqual(sorted(i['path'] for i in items), ['library/platform/crm-pipeline-stages-2.webp', 'library/platform/crm-pipeline-stages.webp'])
        self.assertIn('no such folder', said)

    def test_phone_photo_is_stored_the_right_way_up(self):
        from PIL import Image
        shot = self.tmp / 'phone'; shot.mkdir()
        exif = Image.Exif(); exif[0x0112] = 6  # held upright: the file is 1600 wide with a "turn me" note
        Image.new('RGB', (1600, 900), 'navy').save(shot / 'crew-on-roof.jpg', exif=exif)
        self.config.write_text(json.dumps({'folders': [{'path': str(shot), 'group': 'jobs'}]}))
        item = self.quiet()[0][0]
        self.assertEqual((item['width'], item['height'], item['shape']), (900, 1600, 'tall'))

    def link(self, name='offer-stack.png', size=(1400, 900)):
        from PIL import Image
        Image.new('RGB', size, 'orange').save(self.tmp / name)
        url = (self.tmp / name).as_uri()
        self.config.write_text(json.dumps({'urls': [{'url': url, 'group': 'offer', 'name': 'offer stack', 'source': 'my site', 'approved': True}]}))
        return url, self.tmp / 'out' / 'library-tmp' / ('dl-' + assets.hashlib.sha1(url.encode()).hexdigest()[:10])

    def test_half_a_download_is_never_taken_for_the_file(self):
        url, dest = self.link()
        whole = (self.tmp / 'offer-stack.png').read_bytes()

        class Cut(io.BytesIO):  # the server promised the whole file and the line dropped halfway
            headers = {'Content-Type': 'image/png', 'Content-Length': str(len(whole))}
        with mock.patch.object(assets.urllib.request, 'urlopen', lambda *a, **k: Cut(whole[:len(whole) // 2])):
            items, said = self.quiet()
        self.assertEqual(items, [])
        self.assertIn('skipped', said)
        self.assertFalse(dest.exists(), 'nothing is left where the next sync would take it for the finished file')
        # A leftover .part from a killed run is ignored and replaced.
        Path(str(dest) + '.part').write_bytes(whole[:100])
        items, _ = self.quiet()
        self.assertEqual([(i['path'], i['origin'], i['approved']) for i in items], [('library/offer/offer-stack.webp', url, True)])
        self.assertFalse(Path(str(dest) + '.part').exists())
        self.assertEqual(len(self.quiet()[0]), 1, 'a second sync adds nothing')

    @unittest.skipUnless(HAS_FFMPEG, 'needs ffmpeg')
    def test_clips_keep_their_kind_and_bad_ones_are_left_out(self):
        clips = self.tmp / 'clips'; (clips / 'more').mkdir(parents=True)
        make_video(clips / 'drone-roof.mp4', seconds=1)
        make_video(clips / 'more' / 'drone-roof.mp4', seconds=2)          # same name, different clip
        (clips / 'cut-short.mp4').write_bytes((clips / 'drone-roof.mp4').read_bytes()[:300])  # not a playable video
        self.config.write_text(json.dumps({'folders': [{'path': str(clips), 'group': 'b-roll', 'deep': True}]}))
        items, _ = self.quiet()
        self.assertEqual(sorted((i['path'], i['seconds'], i['shape']) for i in items), [('library/b-roll/drone-roof-2.mp4', 2.0, 'wide'), ('library/b-roll/drone-roof.mp4', 1.0, 'wide')])
        self.assertEqual(self.files(), ['b-roll/drone-roof-2.mp4', 'b-roll/drone-roof.mp4'])
        # A clip behind a link with no file ending, already downloaded by an earlier sync: still a video.
        url = 'https://example.com/media/9f3a'
        dest = self.tmp / 'out' / 'library-tmp' / ('dl-' + assets.hashlib.sha1(url.encode()).hexdigest()[:10])
        make_video(self.tmp / 'walk.mp4', seconds=1, size='180x320')
        shutil.copy(self.tmp / 'walk.mp4', dest)
        self.config.write_text(json.dumps({'urls': [{'url': url, 'group': 'b-roll', 'name': 'walkthrough'}]}))
        with mock.patch.object(assets, 'fetch', side_effect=AssertionError('already downloaded')):
            items, _ = self.quiet()
        new = next(i for i in items if i['origin'] == url)
        self.assertEqual((new['path'], new['kind'], new['shape']), ('library/b-roll/walkthrough.mp4', 'video', 'tall'))

    def test_find_scoring(self):
        items, _ = self.quiet()
        names = lambda q, **k: [Path(i['path']).stem for i in assets.find(q, items, **k)]
        self.assertEqual(len(names([])), 3, 'no words: everything')
        self.assertEqual(names(['the photo of it']), [], 'only filler words: nothing, not everything')
        self.assertEqual(names(['it is'], cleared=True), [])
        # "pipeline" is in one title; the calendar picture has two of the words. Saying a word twice does not move it up.
        self.assertEqual(names(['pipeline pipeline pipeline booked december'])[0], 'booked-calendar-december')
        self.assertEqual(names(['Pipeline, stages!']), ['crm-pipeline-stages'])
        self.assertEqual(assets.score(items[0], ['calendar', 'calendar']), assets.score(items[0], ['calendar']))

    def test_sync_search_and_clearance(self):
        items = assets.sync(self.config)
        self.assertEqual(len(items), 3, 'the tiny image is left out')
        self.assertTrue(all(i['path'].endswith('.webp') and i['width'] == 2000 for i in items))
        self.assertEqual(len(assets.sync(self.config)), 3, 'a second sync adds nothing')
        hit = assets.find(['calendar'])[0]
        self.assertIn('booked-calendar', hit['path'])
        self.assertIn('appointment', hit['tags'], 'spoken words are added as tags')
        held = [i for i in items if not i['approved']]
        self.assertEqual([i['group'] for i in held], ['client-websites'])
        self.assertEqual(held[0]['license'], 'review required')
        cleared = assets.export([], None)
        self.assertEqual(len(cleared), 2)
        self.assertTrue(all(support.approved(c) for c in cleared), 'export matches what the B-roll tool accepts')
        assets.flip({'client-websites'}, True)
        self.assertEqual(len(assets.export([], None)), 3)
        assets.flip({'client-websites'}, False)
        self.assertEqual(len(assets.find([], cleared=True)), 2)

    def test_unknown_source_cannot_be_cleared(self):
        self.config.write_text(json.dumps({'folders': [{'path': str(self.src), 'group': 'mystery', 'match': 'crm-*'}]}))
        assets.sync(self.config)
        assets.flip({'mystery'}, True)
        self.assertFalse(assets.load()[0]['approved'])

    def test_sheet(self):
        assets.sync(self.config)
        out = self.tmp / 'out' / 'library.html'
        assets.sheet(out)
        self.assertIn('Check first', out.read_text())


if __name__ == '__main__':
    unittest.main()
