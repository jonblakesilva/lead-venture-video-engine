import json, os, re, subprocess, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from helpers import HAS_FFMPEG, ROOT, run, words
import clean_cuts, content_type, export_platforms, hooks, social_drafts


def beeps(path, spans, seconds, tone=440):
    gate = '+'.join(f'between(t,{a},{b})' for a, b in spans)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size=180x320:rate=30:duration={seconds}', '-f', 'lavfi', '-i', f'sine=frequency={tone}:duration={seconds}',
                    '-af', f"volume='if({gate},0.8,0)':eval=frame", '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', str(path)], check=True)


class Endings(unittest.TestCase):
    def check(self, text, last):
        return clean_cuts.ending(words(text), last)['complete']

    def test_cut_off_and_complete_endings(self):
        self.assertTrue(self.check('Call them back. Then wait.', 2))
        self.assertFalse(self.check('Call them back because leads go cold', 3))
        self.assertFalse(self.check('Call them back fast every time', 2))
        self.assertFalse(self.check('they said I should call', 1), 'capital I is not a new sentence')
        self.assertTrue(self.check('that is what we do <1.0> Next up is price', 4))
        self.assertTrue(self.check('that is what we do', 4))


@unittest.skipUnless(HAS_FFMPEG, 'ffmpeg not installed')
class Silence(unittest.TestCase):
    def test_cut_moves_out_of_speech_but_not_inside_steady_sound(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'a.mkv'
            beeps(f, [(0, 1.0), (1.2, 3)], 3)
            self.assertGreater(clean_cuts.snap_end(f, 0.98), 1.0)
            start = clean_cuts.snap_start(f, 1.22)
            self.assertTrue(1.12 <= start <= 1.2, start)
            self.assertEqual(clean_cuts.snap_end(f, 2.2), 2.2)

    def test_snapped_edit_keeps_every_kept_word(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            beeps(d / 'in.mkv', [(0.2, 1.0), (1.3, 2.0), (2.3, 3.0)], 3.4)
            # Both cut points sit 40 ms inside the words being kept, as a slightly wrong transcript would.
            (d / 'p.json').write_text(json.dumps({'approved': True, 'cuts': [{'start': 0.97, 'end': 2.33}]}))
            def heard(out):
                raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(out), '-af', 'silencedetect=n=-30dB:d=0.05', '-f', 'null', '-', '-loglevel', 'info'], stderr=subprocess.STDOUT, text=True)
                total = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(out)], text=True))
                return total - sum(float(x) for x in re.findall(r'silence_duration: ([\d.]+)', raw))
            run('scripts/apply_cuts.py', d / 'in.mkv', d / 'p.json', d / 'snap.mp4')
            run('scripts/apply_cuts.py', d / 'in.mkv', d / 'p.json', d / 'hard.mp4', '--no-snap')
            self.assertAlmostEqual(heard(d / 'snap.mp4'), 1.5, delta=0.035)
            self.assertLess(heard(d / 'hard.mp4'), heard(d / 'snap.mp4') - 0.03)

    def test_back_to_back_cuts_do_not_collide(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            beeps(d / 'in.mkv', [(0.2, 1.0), (1.3, 2.0), (2.3, 3.0)], 3.4)
            (d / 'p.json').write_text(json.dumps({'approved': True, 'cuts': [{'start': 1.1, 'end': 1.25}, {'start': 1.25, 'end': 2.2}]}))
            run('scripts/apply_cuts.py', d / 'in.mkv', d / 'p.json', d / 'o.mp4')

    def test_platform_exports_hit_the_loudness_target(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=1080x1920:rate=30:duration=5', '-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=0.05:duration=5', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(d / 's.mp4')], check=True)
            made = export_platforms.export(d / 's.mp4', d / 'up', ['youtube', 'instagram'])
            self.assertEqual([m.name for m in made], ['s-youtube.mp4', 's-instagram.mp4'])
            for m in made:
                self.assertAlmostEqual(float(export_platforms.measure(m)['input_i']), -14, delta=1)


class Framing(unittest.TestCase):
    def test_types(self):
        kind = lambda s: content_type.classify(s)['type']
        self.assertEqual(kind([[{'x': 48, 'size': 22}]] * 8), 'talking-head')
        self.assertEqual(kind([[{'x': 25, 'size': 14}, {'x': 75, 'size': 14}]] * 8), 'podcast')
        self.assertEqual(kind([[]] * 8), 'screen')
        self.assertEqual(kind([[{'x': 90, 'size': 7}]] * 8), 'screen')


class Hooks(unittest.TestCase):
    def test_weak_opener_scores_below_concrete_one(self):
        weak, strong = hooks.score('Hey guys welcome back to my channel'), hooks.score('You lost $18,000 on one missed call.')
        self.assertEqual(weak['verdict'], 'weak')
        self.assertGreater(strong['score'], weak['score'] + 40)
        self.assertEqual(hooks.opening('Stop guessing. Track every lead.'), 'Stop guessing.')

    def test_candidates_carry_opening_and_ending(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 't.json').write_text(json.dumps({'words': words('You lost five jobs last week. ' * 8)}))
            run('scripts/clip_candidates.py', Path(d) / 't.json', Path(d) / 'c.json', '--min', '4', '--max', '9')
            c = json.loads((Path(d) / 'c.json').read_text())['candidates'][0]
            self.assertTrue(c['ending']['complete'])
            self.assertIn('score', c['opening'])
            self.assertEqual(len(json.loads(run('scripts/hooks.py', 'clips', Path(d) / 'c.json').stdout)) > 0, True)


class SocialDrafts(unittest.TestCase):
    content = {'approved': True, 'posts': [{'platform': 'LinkedIn', 'text': 'Reply fast.'}, {'platform': 'tiktok', 'text': 'Watch this.', 'media_url': 'https://example.com/a.mp4'}, {'platform': 'x', 'text': 'Skipped'}]}

    def test_everything_is_a_draft_and_approval_is_required(self):
        items, skipped = social_drafts.build(self.content, {'linkedin': 'A', 'tiktok': 'B'}, 'U')
        self.assertEqual([(i['payload']['status'], i['payload']['type']) for i in items], [('draft', 'post'), ('draft', 'reel')])
        self.assertEqual(len(skipped), 1)
        with self.assertRaises(SystemExit):
            social_drafts.build({**self.content, 'approved': False}, {}, 'U')

    def test_send_uploads_once_and_never_duplicates(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                seen.append((self.path, self.headers['Authorization'], self.headers['Version'], body))
                out = json.dumps({'url': 'https://cdn.example.com/v.mp4', 'fileId': 'f'} if 'upload' in self.path else {'results': {'post': {'_id': 'p1'}}}).encode()
                self.send_response(201); self.end_headers(); self.wfile.write(out)

            def log_message(self, *a):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'HIGHLEVEL_TOKEN': 'tok'}):
                (Path(d) / 'v.mp4').write_bytes(b'video-bytes')
                items, _ = social_drafts.build({'approved': True, 'posts': [{'platform': 'instagram', 'text': 'Hi', 'media': str(Path(d) / 'v.mp4'), 'reel': True}]}, {'instagram': 'A'}, 'U')
                ledger = Path(d) / 'sent.json'
                self.assertEqual(social_drafts.send(items, 'LOC', ledger, base), 1)
                self.assertEqual(social_drafts.send(items, 'LOC', ledger, base), 0)
                self.assertNotIn('tok', ledger.read_text())
        finally:
            server.shutdown(); server.server_close()
        self.assertEqual([s[0] for s in seen], ['/medias/upload-file', '/social-media-posting/LOC/posts'])
        self.assertIn(b'video-bytes', seen[0][3])
        post = json.loads(seen[1][3])
        self.assertEqual((post['status'], post['accountIds'], post['userId'], post['media']), ('draft', ['A'], 'U', [{'url': 'https://cdn.example.com/v.mp4', 'type': 'video/mp4'}]))
        self.assertEqual(seen[1][1:3], ('Bearer tok', '2021-07-28'))


if __name__ == '__main__':
    unittest.main()
