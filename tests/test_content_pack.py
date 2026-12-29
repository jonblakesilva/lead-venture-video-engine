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


if __name__ == '__main__':
    unittest.main()
