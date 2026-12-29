"""Problems found by running a real phone recording through the engine."""
import sys, types, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bad_takes, clip_candidates, level_speech
from transcribe import collect


def timed(text, pauses=None):
    out, t = [], 0.0
    for i, w in enumerate(text.split()):
        t += (pauses or {}).get(i, 0.05)
        out.append({'text': w, 'start': t, 'end': t + 0.2}); t += 0.2
    return out


class RealFootage(unittest.TestCase):
    def test_list_with_or_is_not_a_restart(self):
        self.assertEqual(bad_takes.detect(timed('We know if you need anything or if you know a friend who might.')), [])

    def test_two_words_coming_back_later_are_not_a_restart(self):
        self.assertEqual(bad_takes.detect(timed('They need the service or they know someone who uses the service.')), [])

    def test_repeat_joined_by_and_is_still_a_restart(self):
        self.assertEqual(len(bad_takes.detect(timed('We need the first thing and the first thing is speed.'))), 1)

    def test_short_false_start_needs_a_pause(self):
        cuts = bad_takes.detect(timed('Ask for, ask if you can pay.', {2: 0.64}))
        self.assertEqual([(c['text'], c['confidence']) for c in cuts], [('Ask for,', 'low')])
        self.assertEqual(bad_takes.detect(timed('Ask for, ask if you can pay.')), [])

    def test_parallel_list_is_not_a_restart(self):
        self.assertEqual(bad_takes.detect(timed('If you answer your own phone, run your own estimates, this is for you.')), [])

    def test_clips_start_on_standalone_sentences(self):
        words = timed('Third, you need a business with some history behind it today. Most marketing companies waste $5,000 on strangers every single month. '
                      'We start with the past customers who already paid you once.')
        clips = clip_candidates.candidates(words, 3, 6)
        self.assertTrue(clips[0]['transcript'].startswith('Most marketing'))
        self.assertTrue(all(c['ending']['complete'] for c in clips))

    def test_symbols_join_the_word_before(self):
        w = lambda word, s: types.SimpleNamespace(word=word, start=s, end=s + 0.2, probability=0.9)
        words, _ = collect([types.SimpleNamespace(words=[w(' 20', 0.0), w('%', 0.2), w(' off', 0.4), w(' no', 0.6), w('-brainer', 0.8)])])
        self.assertEqual([x['text'] for x in words], ['20%', 'off', 'no-brainer'])
        self.assertAlmostEqual(words[-1]['end'], 1.0)

    def test_quiet_half_is_lifted(self):
        levels = [-24, -23, -25, -24, -50, -51, -49, -50]
        self.assertAlmostEqual(level_speech.step(levels), -26, delta=1.5)
        out = [v + g for v, g in zip(levels, level_speech.gains(levels))]
        self.assertLess(max(out) - min(out), 0.1)


if __name__ == '__main__':
    unittest.main()
