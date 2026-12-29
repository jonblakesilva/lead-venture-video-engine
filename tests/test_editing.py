import json, tempfile, unittest
from pathlib import Path
from helpers import HAS_FFMPEG, ROOT, make_video, run, words
import bad_takes, multicam, track_speaker


class BadTakes(unittest.TestCase):
    def test_restart_removes_first_attempt_only(self):
        w = words('So the first thing the first thing you need is a profile.')
        cuts = bad_takes.detect(w, fillers=False)
        self.assertEqual(len(cuts), 1)
        self.assertEqual(cuts[0]['kind'], 'restart')
        self.assertEqual(cuts[0]['text'], 'the first thing')
        self.assertAlmostEqual(cuts[0]['end'], w[4]['start'] - bad_takes.PAD, places=2)

    def test_fillers_markers_pauses_and_clean_speech(self):
        kinds = lambda text, **k: [c['kind'] for c in bad_takes.detect(words(text), **k)]
        self.assertEqual(kinds('Reviews um matter a lot.'), ['filler'])
        self.assertEqual(kinds('Reviews um matter a lot.', fillers=False), [])
        self.assertEqual(kinds('Call them back fast. Leads go wrong, let me start over. Leads go cold quickly.'), ['retake-marker'])
        self.assertEqual(kinds('Answer the phone. <2.0> Then follow up.'), ['pause'])
        self.assertEqual(kinds('Answer the phone and then follow up with a text message today.'), [])
        self.assertEqual(kinds('It is kind of blue and you know it.'), [])
        self.assertEqual(kinds('We need reviews. We need them now.'), [])
        self.assertEqual(kinds('Your website should load fast. Your website should load fast on a phone.'), ['restart'])

    def test_cuts_never_overlap_and_start_unapproved(self):
        cuts = bad_takes.detect(words('We we um we need we need um more more reviews. <1.5> Scratch that. We need reviews.'))
        self.assertTrue(cuts)
        for a, b in zip(cuts, cuts[1:]):
            self.assertLess(a['end'], b['start'])
        self.assertTrue(all(c['approved'] is False and c['end'] > c['start'] for c in cuts))

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg not installed')
    def test_only_approved_cuts_are_applied(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make_video(d / 'in.mp4', seconds=4)
            plan = {'approved': True, 'cuts': [{'start': 1.0, 'end': 2.0, 'approved': True}, {'start': 3.0, 'end': 3.5, 'approved': False}]}
            (d / 'plan.json').write_text(json.dumps(plan))
            run('scripts/apply_cuts.py', d / 'in.mp4', d / 'plan.json', d / 'out.mp4')
            self.assertAlmostEqual(multicam.duration_of(d / 'out.mp4'), 3.0, delta=0.15)
            (d / 'plan.json').write_text(json.dumps({**plan, 'approved': False}))
            self.assertNotEqual(run('scripts/apply_cuts.py', d / 'in.mp4', d / 'plan.json', d / 'out2.mp4', check=False).returncode, 0)


class Tracking(unittest.TestCase):
    def test_jitter_is_held_and_moves_are_speed_limited(self):
        dets = [{'t': i * 0.5, 'x': 50 + (1 if i % 2 else -1) * 2, 'y': 40} for i in range(20)]
        self.assertEqual(len({k['x'] for k in track_speaker.smooth(dets, 10)}), 1)
        move = [{'t': i * 0.5, 'x': 30 if i < 10 else 70, 'y': 40} for i in range(30)]
        keys = track_speaker.smooth(move, 15, max_speed=10)
        self.assertEqual(keys[0]['x'], 30)
        self.assertAlmostEqual(keys[-1]['x'], 70, delta=5.1)
        for a, b in zip(keys, keys[1:]):
            self.assertGreater(b['t'], a['t'])
            self.assertLessEqual(abs(b['x'] - a['x']) / (b['t'] - a['t']), 10.01)

    def test_single_misdetection_is_ignored(self):
        dets = [{'t': i * 0.5, 'x': 90 if i == 6 else 40, 'y': 40} for i in range(14)]
        self.assertEqual({k['x'] for k in track_speaker.smooth(dets, 7)}, {40})

    def test_no_faces_falls_back_to_center_and_manual_keys(self):
        self.assertEqual(track_speaker.smooth([], 5), [{'t': 0.0, 'x': 50.0, 'y': 40.0}])
        self.assertEqual(track_speaker.parse_manual('5:30,0:50:35'), [{'t': 0.0, 'x': 50.0, 'y': 35.0}, {'t': 5.0, 'x': 30.0, 'y': 40.0}])
        with self.assertRaises(SystemExit):
            track_speaker.parse_manual('0:150')

    def test_follows_the_same_face(self):
        last = {'x': 30, 'y': 40, 'size': 10}
        cands = [{'x': 32, 'y': 41, 'size': 9}, {'x': 70, 'y': 40, 'size': 20}]
        self.assertEqual(track_speaker.choose(cands, last)['x'], 32)
        self.assertEqual(track_speaker.choose(cands, None)['x'], 70)
        self.assertEqual(track_speaker.choose(cands, None, 'left')['x'], 32)


class Multicam(unittest.TestCase):
    def test_switches_on_speaker_change_with_minimum_shot(self):
        active = [0] * 16 + [1] * 16 + [0] * 2 + [1] * 14
        cuts = multicam.plan_cuts(active, window=0.25, min_shot=2.0)
        self.assertEqual([(c['start'], c['angle']) for c in cuts], [(0.0, 0), (4.0, 1)])

    def test_wide_shot_covers_overlap(self):
        active = [0] * 12 + [-2] * 12 + [1] * 12
        cuts = multicam.plan_cuts(active, wide=2)
        self.assertEqual([c['angle'] for c in cuts], [0, 2, 1])
        self.assertEqual(cuts[1]['reason'], 'overlap')

    def test_levels_and_diarization(self):
        self.assertEqual(multicam.speakers_from_levels([[-10, -60, -12], [-50, -60, -14]]), [0, -1, -2])
        turns = [{'start': 0, 'end': 1, 'speaker': 'A'}, {'start': 1, 'end': 2, 'speaker': 'B'}]
        self.assertEqual(multicam.speakers_from_diarization(turns, {'A': 0, 'B': 1}, 2, 0.5), [0, 0, 1, 1])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg not installed')
    def test_plan_from_real_audio(self):
        public = ROOT / 'public'
        a, b, plan = public / '_test_a.mp4', public / '_test_b.mp4', public / '_test_plan.json'
        try:
            make_video(a, seconds=8, silent_after=4)
            make_video(b, seconds=8, silent_until=4, tone=660)
            run('scripts/multicam.py', plan, a, b)
            data = json.loads(plan.read_text())
            self.assertFalse(data['approved'])
            self.assertEqual([c['angle'] for c in data['cuts']], [0, 1])
            self.assertAlmostEqual(data['cuts'][1]['start'], 4.0, delta=0.5)
        finally:
            for f in (a, b, plan):
                f.unlink(missing_ok=True)


if __name__ == '__main__':
    unittest.main()
