import sys, unittest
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


if __name__ == '__main__':
    unittest.main()
