"""Covers of shorts: which frame is chosen, when none is, where the title goes and how the files are named. No render."""
import json, sys, tempfile, unittest
from pathlib import Path

from helpers import ROOT, words
import cover
import export_platforms as ep

try:
    import cv2, numpy as np
except ImportError:
    cv2 = None

HOOK = 'You get a 10-day, no questions refund, and you own your data.'
LONG_HOOK = "We waive the $1,000 setup fee and you don't pay a dime until your website and system are up and running."
FACE = (748, 422, 373, 373)  # in a 1920x1080 frame, as in the real talk the limits were set on
WORDS = words('One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen')


def note(t, score, **over):
    return {'t': t, 'score': score, 'face': FACE, 'eyes': 2, 'level': 1.0, 'teeth': 0.0, 'gap': 0.008, 'sharp': 0.4, 'moved': 0.03, 'hand': 0.0, 'match': 0.72, **over}


def fake_pool(notes, seen=None):
    """Stands in for content_pack.frame_pool: reports the given notes and hands back the best one's frame."""
    def pool(video, inside, keep=10, report=None):
        if seen is not None:
            seen.extend(inside)
        report.extend(notes)
        return [[n['score'], n['t'], 'frame', n['face']] for n in sorted(notes, key=lambda n: -n['score'])[:1]]
    return pool


def pick(notes, start=0.0, end=10.0, check=lambda frame, face: True, seen=None):
    return cover.choose('clip.mp4', WORDS, start, end, pool=fake_pool(notes, seen), check=check, read=lambda video, t: f'read {t}')


class Choice(unittest.TestCase):
    def test_only_this_shorts_seconds_are_looked_at(self):
        seen = []
        got, _ = pick([note(1.0, 0.9), note(3.0, 0.5), note(8.0, 0.7)], start=2.0, end=5.0, seen=seen)
        self.assertEqual(got[0], 3.0)  # the better frames at 1.0 and 8.0 are outside the short
        self.assertTrue(seen and all(2.0 <= w['start'] and w['end'] <= 5.01 for w in seen))

    def test_best_frame_with_nothing_wrong_wins(self):
        got, _ = pick([note(1.0, 0.9, teeth=0.02), note(2.0, 0.8, eyes=0), note(3.0, 0.6), note(4.0, 0.5)])
        self.assertEqual((got[0], got[1], got[2]), (3.0, 'read 3.0', FACE))

    def test_each_fault_rules_a_frame_out(self):
        usual = {'hand': 0.0, 'match': 0.72}
        self.assertTrue(cover.acceptable(note(1, 0.5), usual))
        for fault in ({'eyes': 0}, {'level': 0.7}, {'teeth': 0.01}, {'gap': 0.05}, {'sharp': 0.1}, {'moved': 0.3}, {'hand': 0.3}, {'match': 0.6}):
            self.assertFalse(cover.acceptable(note(1, 0.5, **fault), usual), fault)

    def test_second_look_at_the_eyes_can_refuse(self):
        got, _ = pick([note(1.0, 0.9), note(3.0, 0.6)], check=lambda frame, face: frame != 'frame')
        self.assertEqual(got[0], 3.0)

    def test_none_when_no_frame_is_good_enough(self):
        got, why = pick([note(1.0, 0.9, gap=0.05), note(2.0, 0.8, eyes=0)])
        self.assertIsNone(got); self.assertIn('closed mouth', why)
        self.assertEqual(pick([])[1], 'no face was found')
        self.assertIsNone(cover.choose('clip.mp4', WORDS[:1], 0, 10, pool=fake_pool([note(1, 1)]))[0])


class Layout(unittest.TestCase):
    def test_cover_numbers_match_the_component(self):
        c = cover.numbers()
        self.assertEqual((c['width'], c['height']), (1080, 1920))
        # A centered 4:5 crop of 1080x1920 keeps 1350 rows: 285 to 1635.
        self.assertEqual((c['safeTop'], c['safeBottom']), ((1920 - 1350) // 2, 1920 - (1920 - 1350) // 2))
        self.assertGreater(c['base'], ep.HOOK['base'])  # bigger than in the video

    def test_title_stays_in_the_safe_rows_and_off_the_face(self):
        c = cover.COVER
        for hook in (HOOK, LONG_HOOK):
            for face in ((222, 750, 663, 663), (300, 420, 400, 400), (300, 1150, 380, 380)):
                plan = cover.layout(hook, face)
                self.assertIsNotNone(plan, (hook, face))
                top, bottom = plan['block']
                self.assertLessEqual(plan['lines'], 3)
                self.assertGreaterEqual(top, c['safeTop']); self.assertLessEqual(bottom, c['safeBottom'])
                head = (face[1] - face[3] * cover.HAIR, face[1] + face[3] * (1 + cover.CHIN))
                self.assertTrue(bottom <= head[0] or top >= head[1], (plan, head))
                self.assertTrue(c['safeTop'] <= plan['logoTop'] and plan['logoTop'] + c['logo'] <= c['safeBottom'])
                self.assertFalse(plan['logoTop'] < bottom and plan['logoTop'] + c['logo'] > top, 'logo on the title')

    def test_title_goes_below_a_face_at_the_top(self):
        self.assertEqual(cover.layout(HOOK, (300, 1150, 380, 380))['place'], 'above')
        self.assertEqual(cover.layout(HOOK, (300, 420, 400, 400))['place'], 'below')

    def test_none_when_the_face_leaves_no_room(self):
        self.assertIsNone(cover.layout(LONG_HOOK, (40, 330, 1000, 1000)))

    def test_type_shrinks_to_three_lines_as_hookfit_does(self):
        size, lines = cover.fit(LONG_HOOK, 600)
        self.assertEqual(lines, 3)
        self.assertEqual(ep.hook_lines(LONG_HOOK, 1080 * (1 - 2 * cover.COVER['side']) / size), 3)
        self.assertGreater(ep.hook_lines(LONG_HOOK, 1080 * (1 - 2 * cover.COVER['side']) / (size + cover.COVER['step'])), 3)
        self.assertGreater(cover.fit(HOOK, 600)[0], size)
        self.assertIsNone(cover.fit(LONG_HOOK, 60))

    def test_crop_follows_the_shorts_focus(self):
        self.assertEqual(cover.crop_box(1920, 1080, FACE, 50), (656, 0, 608, 1080))
        self.assertEqual(cover.crop_box(1920, 1080, FACE, 0)[0], 0)
        self.assertEqual(cover.crop_box(1920, 1080, FACE)[0], round(748 + 373 / 2 - 304))
        self.assertEqual(cover.crop_box(1080, 1920, (300, 700, 400, 400)), (0, 0, 1080, 1920))
        self.assertEqual(cover.focus_at(5, [{'t': 0, 'x': 40}, {'t': 10, 'x': 60}]), 50)
        self.assertIsNone(cover.focus_at(5, []))

    def test_highlight_is_one_word_of_the_hook(self):
        self.assertEqual(cover.highlight(LONG_HOOK), '$1,000')
        self.assertEqual(cover.highlight(HOOK), '10-day')
        for hook in (HOOK, LONG_HOOK, 'Spa Pro Toledo caught eight leads they would have lost without lifting a finger.', 'It works.'):
            h = cover.highlight(hook)
            self.assertTrue(h == '' or (h in hook and ' ' not in h))


@unittest.skipUnless(cv2, 'needs OpenCV')
class Make(unittest.TestCase):
    def make(self, folder, hook=HOOK, ids=(), notes=None, good=True):
        frame = np.full((1080, 1920, 3), 90, 'uint8')
        calls = []

        def render(props_file, out):
            calls.append(json.loads(Path(props_file).read_text(encoding='utf-8')))
            Path(out).write_bytes(b'jpeg')
        (folder / 'run' / 'work').mkdir(parents=True, exist_ok=True)  # as in a run: the cover's props are kept with the other work files
        real = cover.choose
        cover.choose = lambda *a, **k: (((2.0, frame, FACE), '') if good else (None, 'no face was found'))
        try:
            out = cover.make('clip.mp4', WORDS, 0, 10, hook, folder / 'run' / 'shorts' / 'short-01-cover.jpg', {'name': 'Test', 'accent': '#F97316'}, ids,
                             [{'t': 0, 'x': 49.3}], notes, render=render, public=folder / 'public')
        finally:
            cover.choose = real
        return out, calls

    def test_hook_goes_on_word_for_word_and_the_frame_is_9_by_16(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, calls = self.make(Path(tmp))
            self.assertEqual(out, Path(tmp) / 'run' / 'shorts' / 'short-01-cover.jpg')
            self.assertEqual(calls[0]['title'], HOOK)
            self.assertIn(calls[0]['highlight'], HOOK)
            self.assertEqual(calls[0]['brand']['accent'], '#F97316')
            self.assertEqual(cv2.imread(str(Path(tmp) / 'public' / calls[0]['photo'])).shape[:2], (1920, 1080))
            self.assertEqual(calls[0]['frame']['face'][1], round(422 * 1920 / 1080))

    def test_every_style_gets_the_same_cover_under_its_own_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            ids = [n for n in __import__('run').variant_names('short-01', 3).values()]
            out, calls = self.make(Path(tmp), ids=ids)
            made = sorted(f.name for f in out.parent.iterdir())
            self.assertEqual(made, sorted(['short-01-cover.jpg', *(f'{i}-cover.jpg' for i in ids)]))
            self.assertEqual(len(ids), 3); self.assertEqual(len(calls), 1)  # one render, copied
            self.assertTrue(all((out.parent / f).read_bytes() == b'jpeg' for f in made))
        self.assertEqual([p.name for p in cover.names('shorts/short-02-cover.jpg', ['short-02', 'short-02-energy'])], ['short-02-cover.jpg', 'short-02-energy-cover.jpg'])

    def test_no_frame_means_no_file_and_a_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes = []
            out, calls = self.make(Path(tmp), notes=notes, good=False)
            self.assertIsNone(out); self.assertEqual(calls, [])
            self.assertFalse((Path(tmp) / 'run' / 'shorts').exists())
            self.assertEqual(list((Path(tmp) / 'run' / 'work').iterdir()), [])
            self.assertIn('short-01: no cover was made', notes[0])
            self.assertIsNone(self.make(Path(tmp), hook='', notes=notes)[0])
            self.assertEqual(len(notes), 2)

    def test_run_has_a_covers_switch(self):
        import run
        self.assertEqual(run.parser().parse_args(['x.mp4']).covers, 'on')
        self.assertEqual(run.parser().parse_args(['x.mp4', '--covers', 'off']).covers, 'off')


if __name__ == '__main__':
    unittest.main()
