import contextlib, io, re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import content_pack as cp


def talk(text):
    out, t = [], 0.0
    for w in text.split():
        out.append({'text': w, 'start': round(t, 2), 'end': round(t + .25, 2)}); t += .3
    return out


WORDS = talk('Most marketing companies do it backwards today. They sell you ads to find brand new strangers. We start with your past customers instead. '
             'It works. One campaign brought in $18,000 for a tree service. That pays for everything else.')


class ContentPack(unittest.TestCase):
    def test_quotes_stand_alone_and_are_verbatim(self):
        sents = cp.sentences(WORDS)
        picks = cp.pick_quotes(sents, 2)
        self.assertTrue(picks)
        text = ' '.join(w['text'] for w in WORDS)
        for q in picks:
            self.assertIn(q['text'], text)
            self.assertNotIn(q['text'].split()[0].lower(), cp.DEPENDENT)

    def test_pages_keep_order_and_cover_line(self):
        pages = cp.pages(cp.sentences(WORDS), 0, 99)
        self.assertEqual(pages[0]['text'], 'Most marketing companies do it backwards today.')
        self.assertEqual(' '.join(p['text'] for p in pages), ' '.join(w['text'] for w in WORDS))

    def test_invented_words_are_refused(self):
        plan = {'quotes': [{'text': 'We guarantee 50 new jobs.'}], 'carousel': [{'text': 'It works.', 'highlight': 'missing'}]}
        self.assertEqual(len(cp.problems(plan, WORDS)), 2)
        self.assertEqual(cp.problems({'quotes': [{'text': 'It works.', 'stat': '$18,000'}], 'carousel': []}, WORDS), [])

    def test_eleven_looks_are_listed_the_same_everywhere(self):
        root = Path(__file__).resolve().parents[1]
        want = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight']
        self.assertEqual(cp.LOOKS, want)
        import run
        self.assertEqual(run.LOOKS, want)
        mjs = (root / 'scripts' / 'cards.mjs').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r"'(\w+)'", re.search(r'const LOOKS = \[(.*?)\]', mjs).group(1)), want)
        card = (root / 'src' / 'Card.tsx').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r"'(\w+)'", re.search(r'export type Template = (.*?);', card).group(1)), want)
        self.assertEqual(re.findall(r'(\w+):', re.search(r'const looks = \{(.*?)\}', card).group(1)), want)
        for look in want:
            self.assertIn(look, cp.__doc__)

    def test_every_look_and_all_are_accepted(self):
        for look in cp.LOOKS + ['all']:
            # --help comes after the look, so a refused look would stop first with code 2
            with self.assertRaises(SystemExit) as stop, contextlib.redirect_stdout(io.StringIO()):
                cp.main(['video.mp4', 'words.json', 'out', '--template', look, '--help'])
            self.assertEqual(stop.exception.code, 0, look)
        with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()):
            cp.main(['video.mp4', 'words.json', 'out', '--template', 'neon'])
        self.assertEqual(stop.exception.code, 2)

    def test_stories_are_off_unless_asked_for(self):
        import json, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'pack'
            out.mkdir()
            (out / 'plan.json').write_text(json.dumps({'quotes': [{'text': 'It works.'}], 'carousel': []}), encoding='utf-8')
            words = Path(d) / 'words.json'
            words.write_text(json.dumps({'words': WORDS}), encoding='utf-8')
            for extra, want in (([], False), (['--stories'], True)):
                with mock.patch.object(cp.subprocess, 'run') as ran:
                    cp.main(['video.mp4', str(words), str(out), '--check', '--template', 'chat', *extra])
                command = ran.call_args[0][0]
                self.assertEqual(command[0], 'node')
                self.assertEqual('--stories' in command, want)
                self.assertEqual(command[command.index('--template') + 1], 'chat')

    def test_story_cards_are_named_and_sized_as_the_schedule_expects(self):
        root = Path(__file__).resolve().parents[1]
        mjs = (root / 'scripts' / 'cards.mjs').read_text(encoding='utf-8')
        self.assertIn('story: [1080, 1920]', mjs)
        self.assertIn("name('story', i) + '.png'", mjs)   # run.py picks cards/LOOK/story-NN.png up by name
        self.assertIn("name('story', i) + '.jpg'", mjs)   # Instagram Stories take JPEG only (social_drafts.story_media)
        self.assertIn("process.argv.includes('--stories') || plan.stories === true", mjs)
        card = (root / 'src' / 'Card.tsx').read_text(encoding='utf-8')
        # The top and bottom of a story that the apps cover, and the 9:16 test that turns the story layout on. A 4:5 card has no such margins.
        self.assertIn('export const STORY_SAFE = {top: 250, bottom: 340};', card)
        self.assertIn('const story = height >= width * 1.6', card)
        self.assertGreater(1350 / 1080, 1.2)
        self.assertLess(1350 / 1080, 1.6)


if __name__ == '__main__':
    unittest.main()
