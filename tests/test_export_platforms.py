"""Shapes of a finished short: sizes, names, the refusal path and which shape each platform gets. No Remotion."""
import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

from helpers import HAS_FFMPEG, ROOT, make_video, run
import export_platforms as ep

PROPS = {'video': 'clip.mp4', 'durationSeconds': 2, 'words': [], 'visuals': [], 'layout': 'full', 'focusX': 50, 'sourceAspect': 1.7778,
         'focus': [{'t': 0, 'x': 50, 'y': 55}], 'hook': {'text': 'You get a 10-day, no questions refund, and you own your data.', 'end': 2}, 'showBrand': True}


LONG_HOOK = "We waive the $1,000 setup fee and you don't pay a dime until your website and system are up and running."
NODE = shutil.which('node')


def fake_render(calls):
    """Stands in for Remotion: a silent test clip of the size asked for."""
    def render(composition, width, height, props_file, out, entry):
        calls.append((composition, width, height, json.loads(Path(props_file).read_text())['video']))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size={width}x{height}:rate=30:duration=2', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(out)], check=True)
    return render


def tall_entry(folder, landscape_top=0.16):
    """A stand-in src folder whose Short.tsx starts the hook lower in wide frames."""
    (folder / 'src').mkdir()
    (folder / 'src' / 'Short.tsx').write_text(f'top: height * (height > width ? 0.14 : {landscape_top})', encoding='utf-8')
    return folder / 'src' / 'index.tsx'


class Rules(unittest.TestCase):
    def test_every_float_overlay_has_a_verdict_and_the_4_5_frame_rule_is_in_the_component(self):
        self.assertEqual(ep.SAFE_FLOATS | {'spotlight'}, set(ep.NAMES))
        tsx = (ROOT / 'src' / 'scenes' / 'overlays.tsx').read_text(encoding='utf-8')
        # Plain size and a start under the logo in the 4:5 frame only. 9:16 keeps 1.25 and 0.12.
        self.assertIn('feed = tall && h < w * 1.6, u = (Math.min(w, h) / 1080) * (tall && !feed ? 1.25 : 1)', tsx)
        self.assertIn(f'top: h * (feed ? {ep.FLOAT_TOP} : tall ? 0.12 : 0.08)', tsx)
        self.assertGreater(ep.FLOAT_TOP * 1350, ep.LOGO_TOP[True] * 1350 + 76)  # under the logo
        self.assertGreater(ep.FLOAT_TOP * 1350, ep.SQUARE_FROM_FEED)            # inside the square cut

    def test_sizes_and_best_shape(self):
        self.assertEqual(ep.SHAPES, {'vertical': (1080, 1920), 'feed': (1080, 1350), 'square': (1080, 1080), 'wide': (1920, 1080)})
        self.assertEqual(ep.BEST_SHAPE['linkedin'], ['feed', 'square', 'vertical'])
        self.assertEqual(ep.BEST_SHAPE['facebook'], ['feed', 'vertical'])
        for name in ('instagram', 'tiktok', 'youtube'):
            self.assertEqual(ep.BEST_SHAPE[name], ['vertical'])
        self.assertEqual(ep.BEST_SHAPE['google'], [])

    def test_best_file_takes_the_first_one_made(self):
        files = {'vertical': 'v.mp4', 'feed': None, 'square': 's.mp4', 'skipped': {'feed': 'no'}}
        self.assertEqual(ep.best_file('linkedin', files), ('square', 's.mp4'))
        self.assertEqual(ep.best_file('facebook', files), ('vertical', 'v.mp4'))
        self.assertEqual(ep.best_file('linkedin', {**files, 'feed': 'f.mp4'}), ('feed', 'f.mp4'))
        self.assertEqual(ep.best_file('google', files), (None, None))
        self.assertEqual(ep.best_file('instagram', {'feed': 'f.mp4'}), (None, None))

    def test_base_name(self):
        self.assertEqual(ep.base_name('a/short-01-youtube.mp4'), 'short-01')
        self.assertEqual(ep.base_name('short-01.mp4'), 'short-01')

    def test_reasons(self):
        with tempfile.TemporaryDirectory() as d:
            entry = tall_entry(Path(d))
            self.assertIsNone(ep.why_not('feed', PROPS, entry))
            self.assertIsNone(ep.why_not('square', PROPS, entry))
            self.assertIsNone(ep.why_not('wide', PROPS, entry))
            self.assertIn('not widescreen', ep.why_not('wide', {**PROPS, 'sourceAspect': 0.5625}, entry))
            # A title too long to fit in 3 lines even at the smallest type is still refused. So is one that fits but would reach the forehead.
            self.assertIn('too long for this shape', ep.why_not('feed', {**PROPS, 'hook': {'text': 'word ' * 40, 'end': 5}}, entry))
            self.assertIn('too long for this shape', ep.why_not('wide', {**PROPS, 'hook': {'text': 'word ' * 40, 'end': 5}}, entry))
            self.assertIn('cover the face', ep.why_not('feed', {**PROPS, 'focus': [{'t': 0, 'x': 50, 'y': 36}]}, entry))
            # The 104-letter title that used to be refused for the feed now gets smaller type and fits.
            self.assertIsNone(ep.why_not('feed', {**PROPS, 'hook': {'text': LONG_HOOK, 'end': 6}, 'focus': [{'t': 0, 'x': 50, 'y': 56.8}]}, entry))
            # Floating graphics at the top fit the 4:5 picture and its square cut when they end above the face (focus y 55: hairline 527px down).
            float_ = lambda scene, **more: {**PROPS, 'visuals': [{'start': 3, 'end': 5, 'mode': 'float', 'scene': scene}], **more}
            for scene in ({'id': 'stat-pop', 'title': 'brought in', 'metric': 18000, 'position': 'top'}, {'id': 'review-stars', 'values': [55, 150]}, {'id': 'text-bubble', 'items': ['Reply to my message']},
                          {'id': 'callout-arrow', 'title': 'This part'}, {'id': 'progress-steps', 'items': ['Call', 'Quote', 'Book']}, {'id': 'price-slash', 'values': [500, 199]},
                          {'id': 'toast-stack', 'items': ['New lead']}, {'id': 'timeline-bar', 'items': ['Kickoff', 'Live'], 'labels': ['Day 1', 'Day 7']}):
                for shape in ('feed', 'square'):
                    self.assertIsNone(ep.why_not(shape, float_(scene), entry), (shape, scene['id']))
            # Too tall for where this face is: three messages, or the calendar. The reason names the graphic and the time.
            tall = ep.why_not('square', float_({'id': 'text-bubble', 'title': 'Text message', 'items': ['Hey Sam, thanks for your business!', 'Thanks! My neighbor needs you too.', 'Send them my way.']}), entry)
            self.assertIn('text messages graphic at 3s would cover the face', tall)
            self.assertIn('calendar', ep.why_not('feed', float_({'id': 'calendar-fill', 'metric': 17}), entry))
            self.assertIsNone(ep.why_not('square', float_({'id': 'calendar-fill', 'metric': 17}, focus=[{'t': 0, 'x': 50, 'y': 62}]), entry))  # a lower face leaves room
            # Placed lower for the vertical frame, an overlay lands on the face here. The spotlight box points by percent of the vertical frame.
            self.assertIn('cover the face', ep.why_not('square', float_({'id': 'stat-pop', 'position': 'bottom'}), entry))
            self.assertIn('cover the face', ep.why_not('feed', float_({'id': 'keyword-pill', 'keyword': 'Speed', 'position': 'center'}), entry))
            self.assertIn('spotlight box', ep.why_not('square', float_({'id': 'spotlight', 'values': [18, 30, 64, 22]}), entry))
            self.assertIn('not been checked', ep.why_not('square', float_({'id': 'brand-new-overlay'}), entry))
            self.assertIsNone(ep.why_not('wide', float_({'id': 'stat-pop', 'position': 'bottom'}, hook=None), entry))  # the wide frame is drawn its own way
            self.assertIn('graphics not checked for the square cut: checklist', ep.why_not('square', {**PROPS, 'visuals': [{'start': 0, 'end': 1, 'mode': 'panel', 'scene': {'id': 'checklist'}}]}, entry))
            self.assertIsNone(ep.why_not('square', {**PROPS, 'visuals': [{'start': 0, 'end': 1, 'mode': 'float', 'scene': {'id': 'keyword-pill'}}]}, entry))
            self.assertIn('clip', ep.why_not('square', {**PROPS, 'progress': True}, entry))
        with tempfile.TemporaryDirectory() as d:
            # A wide frame where the hook starts above the end of the logo is refused, unless there is no hook or no logo.
            entry = tall_entry(Path(d), 0.08)
            self.assertIn('logo', ep.why_not('wide', PROPS, entry))
            self.assertIsNone(ep.why_not('wide', {**PROPS, 'showBrand': False}, entry))
            self.assertIsNone(ep.why_not('wide', {**PROPS, 'hook': None}, entry))

    def test_hook_type_shrinks_to_three_lines_tall_and_two_wide(self):
        base, low = ep.HOOK['base'], ep.HOOK['min']
        for text in ('Stop losing leads to voicemail.', PROPS['hook']['text']):
            for shape in ('vertical', 'feed', 'wide'):
                size, lines, most = ep.hook_fit(text, *ep.SHAPES[shape])
                self.assertEqual(size, base, 'a title that already fits keeps its size')
                self.assertLessEqual(lines, most)
        for shape, most in (('vertical', 3), ('feed', 3), ('wide', 2)):
            size, lines, allowed = ep.hook_fit(LONG_HOOK, *ep.SHAPES[shape])
            self.assertEqual((allowed, lines <= most), (most, True), shape)
            self.assertTrue(low <= size < base, (shape, size))
        self.assertEqual(ep.hook_fit(LONG_HOOK, 1080, 1920)[0], ep.hook_fit(LONG_HOOK, 1080, 1350)[0], 'same width, same type')
        self.assertEqual(ep.hook_fit(LONG_HOOK, 540, 960)[0] * 2, ep.hook_fit(LONG_HOOK, 1080, 1920)[0], 'the size follows the frame')
        size, lines, most = ep.hook_fit('word ' * 60, 1080, 1920)
        self.assertEqual(size, low, 'never smaller than the smallest size')
        self.assertGreater(lines, most)
        self.assertEqual(ep.hook_lines('Supercalifragilisticexpialidocious ' * 2, 10), 4, 'a word wider than the box takes its own lines')

    def test_numbers_come_from_the_composition(self):
        hook, widths = ep.hook_numbers()
        self.assertEqual((hook['base'], hook['min']), (62, 36))
        self.assertGreater(len(widths), 90)
        self.assertEqual(ep.hook_numbers(ROOT / 'missing.ts')[0]['base'], 62)
        # The guard reads where the title starts from Short.tsx by pattern. Wide frames start it under the logo.
        self.assertEqual(ep.hook_top(), {True: 0.14, False: 0.16})
        self.assertEqual(ep.hook_top(), ep.HOOK_TOP)
        self.assertIn('hookFit(text, width, height)', (ROOT / 'src' / 'Short.tsx').read_text())

    @unittest.skipUnless(NODE, 'Node is not installed')
    def test_python_and_the_composition_agree(self):
        texts = ['Stop losing leads to voicemail.', PROPS['hook']['text'], LONG_HOOK, 'word ' * 60, 'MOST COMPANIES DO IT BACKWARDS, AND IT COSTS THEM 40% OF THEIR LEADS.']
        sizes = [[1080, 1920], [1080, 1350], [1920, 1080], [720, 1280]]
        js = f"import('{(ROOT / 'src' / 'hookFit.ts').as_posix()}').then(m=>console.log(JSON.stringify({json.dumps(texts)}.map(t=>{json.dumps(sizes)}.map(([w,h])=>{{const f=m.hookFit(t,w,h);return [f.size,f.lines,f.maxLines]}})))))"
        r = subprocess.run([NODE, '--experimental-strip-types', '-e', js], capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0 and 'experimental-strip-types' in r.stderr:
            self.skipTest('This Node cannot read TypeScript directly')
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        for text, row in zip(texts, got):
            for (w, h), drawn in zip(sizes, row):
                size, lines, most = ep.hook_fit(text, w, h)
                self.assertAlmostEqual(drawn[0], size, places=6, msg=text)
                self.assertEqual(drawn[1:], [lines, most], text)

    def test_render_command(self):
        cmd = ep.render_command('Short', 1080, 1350, 'p.json', 'o.mp4')
        self.assertEqual(cmd[:6], ['npx', 'remotion', 'render', str(ROOT / 'src' / 'index.tsx'), 'Short', 'o.mp4'])
        self.assertIn('--width=1080', cmd)
        self.assertIn('--height=1350', cmd)
        self.assertIn('--props=p.json', cmd)


@unittest.skipUnless(HAS_FFMPEG, 'FFmpeg is not installed')
class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.short = self.dir / 'short-01.mp4'
        make_video(self.short, seconds=2, size='1080x1920')
        self.entry = tall_entry(self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_shapes_are_made_with_the_right_size_name_length_and_sound(self):
        calls, out = [], self.dir / 'out'
        got = ep.export_shapes(self.short, out, PROPS, ('vertical', 'feed', 'square', 'wide'), render=fake_render(calls), entry=self.entry)
        self.assertEqual(got['skipped'], {})
        self.assertEqual(got['vertical'], self.short)
        # One drawing for feed and square together, one for wide.
        self.assertEqual(calls, [('Short', 1080, 1350, 'clip.mp4'), ('Landscape', 1920, 1080, 'clip.mp4')])
        source = ep.probe(self.short)
        for shape in ('feed', 'square', 'wide'):
            self.assertEqual(got[shape], out / f'short-01-{shape}.mp4')
            made = ep.probe(got[shape])
            self.assertEqual(made['size'], ep.SHAPES[shape])
            self.assertAlmostEqual(made['duration'], source['duration'], delta=0.1)
            self.assertEqual(made['audio'], 'aac')
        self.assertEqual(sorted(f.name for f in out.iterdir()), ['short-01-feed.mp4', 'short-01-square.mp4', 'short-01-wide.mp4'])
        # The sound is the short's own, copied: same packets, so the loudness cannot have moved.
        md5 = lambda f: subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(f), '-map', '0:a', '-c', 'copy', '-f', 'md5', '-'])
        self.assertEqual(md5(got['feed']), md5(self.short))
        # A second go keeps the finished files and draws nothing.
        again = ep.export_shapes(self.short, out, PROPS, ('feed', 'square', 'wide'), render=fake_render(calls), entry=self.entry)
        self.assertEqual(len(calls), 2)
        self.assertEqual(again['feed'], got['feed'])

    def test_refusal_gives_a_reason_and_writes_nothing(self):
        out, calls = self.dir / 'out', []
        got = ep.export_shapes(self.short, out, None, ('feed', 'square', 'wide'), render=fake_render(calls))
        self.assertEqual([got['feed'], got['square'], got['wide']], [None, None, None])
        self.assertEqual(set(got['skipped']), {'feed', 'square', 'wide'})
        self.assertIn('props', got['skipped']['feed'])
        tall = {**PROPS, 'sourceAspect': 0.5625, 'progress': True}
        got = ep.export_shapes(self.short, out, tall, ('square', 'wide'), render=fake_render(calls), entry=self.entry)
        self.assertIn('not widescreen', got['skipped']['wide'])
        self.assertIn('clip', got['skipped']['square'])
        self.assertEqual(calls, [])
        self.assertFalse(out.exists())

    def test_wrong_result_is_not_kept(self):
        def short_render(composition, width, height, props_file, out, entry):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size={width}x{height}:rate=30:duration=1', '-pix_fmt', 'yuv420p', str(out)], check=True)
        out = self.dir / 'out'
        got = ep.export_shapes(self.short, out, PROPS, ('feed',), render=short_render, entry=self.entry)
        self.assertIsNone(got['feed'])
        self.assertIn('long', got['skipped']['feed'])
        self.assertEqual(list(out.iterdir()), [])

        def broken(*args):
            raise subprocess.CalledProcessError(1, 'npx')
        got = ep.export_shapes(self.short, out, PROPS, ('wide',), render=broken, entry=self.entry)
        self.assertIn('render failed', got['skipped']['wide'])
        self.assertEqual(list(out.iterdir()), [])

    def test_only_vertical_shorts(self):
        wide = self.dir / 'wide.mp4'
        make_video(wide, seconds=1)
        with self.assertRaises(ValueError):
            ep.export_shapes(wide, self.dir / 'out', PROPS, ('feed',))
        with self.assertRaises(ValueError):
            ep.export_shapes(self.short, self.dir / 'out', PROPS, ('round',))

    def test_command_line_vertical_is_unchanged(self):
        out = self.dir / 'upload'
        r = run(ROOT / 'scripts' / 'export_platforms.py', self.short, out, '--platform', 'instagram', 'youtube')
        self.assertEqual(r.stdout.split(), [str(out / 'short-01-instagram.mp4'), str(out / 'short-01-youtube.mp4')])
        self.assertEqual(sorted(f.name for f in out.iterdir()), ['short-01-instagram.mp4', 'short-01-youtube.mp4'])
        self.assertEqual(ep.probe(out / 'short-01-youtube.mp4')['size'], (1080, 1920))
        # Other shapes without props are refused on stderr, and no file is written for them.
        r = run(ROOT / 'scripts' / 'export_platforms.py', self.short, self.dir / 'more', '--shape', 'feed', 'square')
        self.assertEqual(r.stdout.strip(), '')
        self.assertIn('feed was not made', r.stderr)
        self.assertFalse((self.dir / 'more').exists())


if __name__ == '__main__':
    unittest.main()
