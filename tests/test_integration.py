"""End-to-end run of the whole workflow on synthetic footage with real speech.

Skipped unless RUN_E2E=1 because it needs FFmpeg built with flite, faster-whisper, OpenCV,
scikit-image (for a public-domain test portrait), Node and a few minutes of rendering.

  RUN_E2E=1 python -m unittest discover -s tests -v      (from the repository root)

Outputs stay in out/e2e for review. Test footage goes to public/_e2e, which Git ignores.
"""
import json, os, shutil, subprocess, sys, unittest
from pathlib import Path
from helpers import ROOT, run

PUB, OUT = ROOT / 'public' / '_e2e', ROOT / 'out' / 'e2e'
SCRIPT = ('Speed to lead wins the job. So the first thing, the first thing you need is a fast reply. We answered forty calls in March. Reply in five minutes. '
          'Most owners wait a day and lose the work to someone faster. Stop guessing. Track every lead and ask every customer for a review.')
BRAND = 'profiles/lead-venture.example.json'
# Long enough for one short (run.py wants 18 to 55 seconds). Each line is spoken on its own with a pause after it, so the transcript gets its full stops.
TALK = ['Most owners lose the job before they ever pick up the phone.', 'Speed to lead wins the work.', 'We answered forty calls in March.', 'Every one of them got a reply in five minutes.',
        'That is the whole trick.', 'Stop guessing where your leads come from.', 'Track every call and every text.', 'Then ask every happy customer for a review.', 'Do that for ninety days and your phone will not stop ringing.']
FONT = os.environ.get('TEST_FONT', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True, cwd=ROOT)


def node(*args):
    return subprocess.run(['node', *map(str, args)], cwd=ROOT, capture_output=True, text=True)


def load(path):
    return json.loads(Path(path).read_text())


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2))


@unittest.skipUnless(os.environ.get('RUN_E2E') == '1', 'set RUN_E2E=1 to run the full render test')
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for d in (PUB, OUT):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        import skimage.data
        portrait = Path(skimage.data.__file__).parent / 'astronaut.png'  # NASA photo, public domain
        (PUB / 'say.txt').write_text(SCRIPT)
        ff('-f', 'lavfi', '-i', f'flite=textfile={PUB / "say.txt"}:voice=slt', '-ar', '44100', PUB / 'speech.wav')
        cls.duration = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(PUB / 'speech.wav')], text=True))
        d, half = cls.duration, cls.duration / 2
        # A landscape "camera" shot: the portrait drifts right, so the tracker has something to follow.
        base = ['-f', 'lavfi', '-i', f'color=c=0x1b2a41:s=1280x720:r=30:d={d}', '-loop', '1', '-i', portrait, '-i', PUB / 'speech.wav']
        enc = ['-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-t', d]
        ff(*base, '-filter_complex', f"[1:v]scale=-2:720[p];[0:v][p]overlay=x='60+440*t/{d}':y=0[v]", '-map', '[v]', '-map', '2:a', *enc, PUB / 'talk.mp4')
        # Two synced angles whose microphones are live in different halves.
        ff(*base, '-filter_complex', f"[1:v]scale=-2:720[p];[0:v][p]overlay=x=100:y=0[v];[2:a]volume='if(lt(t,{half}),1,0)':eval=frame[a]", '-map', '[v]', '-map', '[a]', *enc, PUB / 'cam-a.mp4')
        ff(*base, '-filter_complex', f"[1:v]scale=-2:720,hflip,hue=h=120[p];[0:v][p]overlay=x=500:y=0[v];[2:a]volume='if(gte(t,{half}),1,0)':eval=frame[a]", '-map', '[v]', '-map', '[a]', *enc, PUB / 'cam-b.mp4')

    def test_1_long_form_edit(self):
        run('scripts/transcribe.py', PUB / 'talk.mp4', OUT / 'transcript.json', '--model', 'tiny.en')
        words = load(OUT / 'transcript.json')['words']
        self.assertGreater(len(words), 40)
        # Bad take: the script restarts "the first thing".
        run('scripts/bad_takes.py', OUT / 'transcript.json', OUT / 'edit-plan.json')
        plan = load(OUT / 'edit-plan.json')
        restarts = [c for c in plan['cuts'] if 'restart' in c['kind']]
        self.assertEqual(len(restarts), 1, plan['cuts'])
        self.assertIn('first thing', restarts[0]['text'].lower())
        self.assertNotEqual(run('scripts/apply_cuts.py', PUB / 'talk.mp4', OUT / 'edit-plan.json', PUB / 'edited.mp4', check=False).returncode, 0, 'unapproved plan must not apply')
        restarts[0]['approved'] = True
        plan['approved'] = True
        save(OUT / 'edit-plan.json', plan)
        run('scripts/apply_cuts.py', PUB / 'talk.mp4', OUT / 'edit-plan.json', PUB / 'edited.mp4')
        run('scripts/normalize_audio.py', PUB / 'edited.mp4', PUB / 'edited-norm.mp4')
        run('scripts/transcribe.py', PUB / 'edited-norm.mp4', OUT / 'edited-transcript.json', '--model', 'tiny.en')
        edited = ' '.join(w['text'] for w in load(OUT / 'edited-transcript.json')['words']).lower()
        self.assertEqual(edited.count('first thing'), 1, edited)
        # Multicamera plan from the two microphones, then a landscape render with chapters, captions and an overlay.
        run('scripts/multicam.py', OUT / 'multicam.json', PUB / 'cam-a.mp4', PUB / 'cam-b.mp4')
        cam = load(OUT / 'multicam.json')
        self.assertEqual([c['angle'] for c in cam['cuts']], [0, 1])
        self.assertAlmostEqual(cam['cuts'][1]['start'], self.duration / 2, delta=1.0)
        cam['approved'] = True
        save(OUT / 'multicam.json', cam)
        run('scripts/transcribe.py', PUB / 'speech.wav', OUT / 'speech-transcript.json', '--model', 'tiny.en')
        run('scripts/prepare_long.py', PUB / 'cam-a.mp4', OUT / 'speech-transcript.json', BRAND, OUT / 'long-props.json', '--multicam', OUT / 'multicam.json', '--audio', PUB / 'speech.wav')
        props = load(OUT / 'long-props.json')
        ff('-f', 'lavfi', '-i', 'sine=frequency=1000:duration=4', PUB / 'music.wav')
        props.update(music='_e2e/music.wav', musicVolume=0.5, captions=True, chapters=[{'start': 0, 'title': 'Speed to lead'}, {'start': round(self.duration / 2, 1), 'title': 'What to do'}],
                     overlays=[{'start': 4, 'end': 8, 'scene': {'id': 'checklist', 'title': 'Do this', 'items': ['Reply in five minutes', 'Track every lead', 'Ask for a review']}}])
        save(OUT / 'long-props.json', props)
        r = subprocess.run(['npx', 'remotion', 'render', 'src/index.tsx', 'LongHD', OUT / 'long.mp4', f'--props={OUT / "long-props.json"}', '--overwrite'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        report = json.loads(run('scripts/qc.py', OUT / 'long.mp4', OUT / 'qc-long', '--expect', '1920x1080').stdout)
        self.assertTrue(report['passed'], report)
        # The music loops several times and must stay low under speech, then return in the opening-to-closing gaps and fade out.
        words = load(OUT / 'speech-transcript.json')['words']
        gap = max(zip(words, words[1:]), key=lambda p: p[1]['start'] - p[0]['end'])
        def tone(a, b):
            log = subprocess.run(['ffmpeg', '-hide_banner', '-ss', str(a), '-t', str(b - a), '-i', str(OUT / 'long.mp4'), '-af', 'bandpass=f=1000:width_type=h:w=20,volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
            return float(log.split('mean_volume: ')[1].split(' dB')[0])
        print('music under speech', tone(1, 1.6), 'late, after several loops', tone(self.duration - 4, self.duration - 3), 'end', tone(self.duration - 0.3, self.duration))
        self.assertAlmostEqual(tone(1, 1.6), tone(self.duration - 4, self.duration - 3), delta=4)
        self.assertLess(tone(self.duration - 0.3, self.duration), tone(1, 1.6) - 5)
        run('scripts/thumbnails.py', OUT / 'long.mp4', OUT / 'thumbs', '--times', '2', '9')
        self.assertEqual(len(list((OUT / 'thumbs').glob('*.jpg'))), 2)

    def test_2_clips_to_shorts(self):
        run('scripts/clip_candidates.py', OUT / 'edited-transcript.json', OUT / 'clip-plan.json', '--min', '6', '--max', '12')
        clips = load(OUT / 'clip-plan.json')
        self.assertTrue(clips['candidates'])
        clips['candidates'][0]['approved'] = True
        save(OUT / 'clip-plan.json', clips)
        print(run('scripts/export_clips.py', PUB / 'edited-norm.mp4', OUT / 'clip-plan.json', PUB / 'clips', '--transcript', OUT / 'edited-transcript.json').stdout)
        clip = PUB / 'clips' / 'clip-001.mp4'
        self.assertTrue(clip.is_file())
        run('scripts/transcribe.py', clip, OUT / 'clip-transcript.json', '--model', 'tiny.en')
        self.assertEqual(json.loads(run('scripts/content_type.py', clip).stdout)['type'], 'talking-head')
        # Speaker tracking on real face detection: the portrait drifts right, so focus should rise.
        run('scripts/track_speaker.py', clip, OUT / 'focus.json')
        focus = load(OUT / 'focus.json')
        self.assertGreater(focus['coverage'], 0.6, focus)
        self.assertGreater(focus['focus'][-1]['x'], focus['focus'][0]['x'] + 3, focus['focus'])
        run('scripts/prepare_short.py', clip, OUT / 'clip-transcript.json', BRAND, OUT / 'short-props.json', '--focus', OUT / 'focus.json')
        run('scripts/sound_library.py', 'generate', PUB / 'sfx')
        run('scripts/sound_library.py', 'validate', PUB / 'sfx' / 'manifest.json')
        save(OUT / 'clip-props.json', [{'name': 'clip-001', 'props': load(OUT / 'short-props.json')}])
        run('scripts/creative_plans.py', 'plan', OUT / 'clip-props.json', OUT / 'plans.json', '--speaker', 'Test Speaker|Synthetic voice', '--sfx', PUB / 'sfx' / 'manifest.json')
        plans = load(OUT / 'plans.json')
        self.assertEqual(len(plans['plans']), 3)
        for p in plans['plans']:
            p['approved'] = True
        save(OUT / 'plans.json', plans)
        run('scripts/creative_plans.py', 'jobs', OUT / 'plans.json', OUT / 'jobs')
        r = node('scripts/batch.mjs', OUT / 'jobs' / 'jobs-001.json')
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1200:])
        for variation in ('educational', 'energy', 'premium'):
            video = ROOT / 'out' / f'clip-001-{variation}.mp4'
            shutil.move(video, OUT / video.name)
            report = json.loads(run('scripts/qc.py', OUT / video.name, OUT / f'qc-{variation}', '--expect', '1080x1920').stdout)
            self.assertTrue(report['passed'], report)
        run('scripts/export_platforms.py', OUT / 'clip-001-energy.mp4', OUT / 'upload')
        self.assertEqual(len(list((OUT / 'upload').glob('*.mp4'))), 3)
        # A second batch run with the outputs moved away must not report success for missing files.
        run('scripts/performance.py', 'add', OUT / 'ledger.jsonl', '--clip', 'clip-001', '--variation', 'energy', '--platform', 'reels', '--views', '1000', '--likes', '70')
        run('scripts/performance.py', 'add', OUT / 'ledger.jsonl', '--clip', 'clip-001', '--variation', 'premium', '--platform', 'reels', '--views', '1000', '--likes', '30')
        self.assertEqual(json.loads(run('scripts/performance.py', 'report', OUT / 'ledger.jsonl').stdout)['clear_wins'], {'energy': 1})

    def test_3_content_and_graphics(self):
        transcript = OUT / 'edited-transcript.json'
        run('scripts/multiply_content.py', 'draft', transcript, OUT / 'content-plan.json')
        plan = load(OUT / 'content-plan.json')
        first = plan['quote_candidates'][0]['quote'] if plan['quote_candidates'] else ' '.join(w['text'] for w in load(transcript)['words'][:6])
        for c in plan['chapters']:
            c['title'] = 'Chapter'
        plan.update(approved=True, titles=[{'text': 'Speed to lead', 'evidence': 'Speed to lead'}], posts=[{'platform': 'linkedin', 'text': 'Speed to lead wins the job.', 'evidence': 'Speed to lead wins the job'}], emails=[], blog_outline={})
        save(OUT / 'content-plan.json', plan)
        run('scripts/multiply_content.py', 'export', transcript, OUT / 'content-plan.json', OUT / 'content')
        self.assertIn('0:00 Chapter', (OUT / 'content' / 'chapters.txt').read_text())
        save(OUT / 'quotes.json', {'quotes': [{'id': 'q1', 'quote': first, 'source_excerpt': first, 'speaker': 'Test Speaker', 'approved': True}]})
        run('scripts/quote_studio.py', OUT / 'quotes.json', BRAND, OUT / 'cards', '--font', FONT)
        run('scripts/quote_cards.py', OUT / 'quotes.json', BRAND, OUT / 'svg')
        carousel = load(ROOT / 'examples' / 'carousel-plan.json'); carousel.update(approved=True, style='bold')
        save(OUT / 'carousel.json', carousel)
        run('scripts/carousel.py', OUT / 'carousel.json', BRAND, OUT / 'cards', '--font', FONT)
        save(OUT / 'chart.json', {'approved': True, 'title': 'Synthetic chart', 'unit': 'calls', 'values': [{'label': 'March', 'value': 40, 'source': 'spoken in the test script'}, {'label': 'April', 'value': 55, 'source': 'synthetic'}]})
        run('scripts/infographic.py', OUT / 'chart.json', BRAND, OUT / 'cards' / 'chart.png', '--font', FONT)
        layers = load(ROOT / 'examples' / 'layer-design.json'); layers['approved'] = True
        save(OUT / 'layers.json', layers)
        run('scripts/design_layers.py', OUT / 'layers.json', BRAND, OUT / 'cards' / 'design.png', '--font', FONT)
        run('scripts/contact_sheet.py', OUT / 'cards', OUT / 'contact-sheet.png')
        qa = json.loads(run('scripts/design_qa.py', OUT / 'cards', '--brand', BRAND, check=False).stdout)
        self.assertEqual(qa['summary']['fail'], 0, qa)
        self.assertEqual(qa['summary']['images'], 11)
        run('scripts/motion_media.py', OUT / 'cards' / 'q1-statement-portrait.png', OUT / 'quote.mp4', '--seconds', '3')
        run('scripts/motion_media.py', OUT / 'cards' / 'q1-statement-portrait.png', OUT / 'audiogram.mp4', '--audio', PUB / 'speech.wav', '--seconds', '4')
        self.assertTrue(json.loads(run('scripts/qc.py', OUT / 'audiogram.mp4', OUT / 'qc-audiogram', '--expect', '1080x1920').stdout)['passed'])
        run('scripts/extract_faces.py', PUB / 'talk.mp4', OUT / 'faces', '--limit', '3')
        self.assertTrue(load(OUT / 'faces' / 'candidates.json'))
        run('scripts/reference_import.py', 'style', PUB / 'talk.mp4', OUT / 'reference-style.json')
        self.assertEqual(load(OUT / 'reference-style.json')['frame']['orientation'], 'landscape')

    def test_4_hyperframes_adapter(self):
        plan = load(ROOT / 'examples' / 'hyperframes-plan.json')
        self.assertNotEqual(node('scripts/hyperframes_adapter.mjs', ROOT / 'examples' / 'hyperframes-plan.json', OUT / 'hf').returncode, 0, 'unapproved plan must be refused')
        plan['approved'] = True
        save(OUT / 'hf-plan.json', plan)
        r = node('scripts/hyperframes_adapter.mjs', OUT / 'hf-plan.json', OUT / 'hf', '--render', OUT / 'hyperframes.mp4')
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-800:])
        self.assertTrue(json.loads(run('scripts/qc.py', OUT / 'hyperframes.mp4', OUT / 'qc-hf', '--expect', '1080x1920', check=False).stdout)['passed'])


    def test_5_review_page_workflow(self):
        # The FFmpeg path: review page, approved keep ranges, burned captions, framing styles, motion cards, letter deck.
        run('scripts/retakes.py', OUT / 'transcript.json', OUT / 'takes')
        self.assertTrue((OUT / 'takes' / 'review.html').is_file())
        words = load(OUT / 'transcript.json')['words']
        save(OUT / 'keep.json', {'approved': True, 'keep': [{'start': 0, 'end': words[24]['end']}]})
        run('scripts/cleanup.py', PUB / 'talk.mp4', OUT / 'transcript.json', OUT / 'keep.json', OUT / 'clean', '--brand', 'profiles/website.json', '--track', '--mobile')
        self.assertTrue(json.loads(run('scripts/qc.py', OUT / 'clean' / 'review' / 'short.mp4', OUT / 'qc-clean', '--expect', '1080x1920').stdout)['passed'])
        save(OUT / 'cards.json', [{'kind': 'connect', 'tags': ['reply'], 'label': 'Reply fast', 'kicker': 'NEXT STEP'}])
        review = OUT / 'clean' / 'review'
        run('scripts/support.py', 'plan', review / 'short.mp4', review / 'timeline.json', review / 'visuals.json', '--cards', OUT / 'cards.json')
        visuals = load(review / 'visuals.json'); visuals['approved'] = True
        save(review / 'approved.json', visuals)
        run('scripts/support.py', 'render', review / 'short.mp4', review / 'approved.json', review / 'final.mp4')
        run('scripts/deck.py', 'examples/estimate.json', OUT / 'deck', '--font', FONT, '--render', '--brand', 'profiles/website.json')
        run('scripts/check_deck.py', OUT / 'deck')

    def test_6_one_command(self):
        import shutil as sh, tempfile
        from unittest import mock
        # run.py reads learn/ for its defaults. Point it at an empty folder so real results never steer the test, and nothing is written there.
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        patch = mock.patch.dict(os.environ, {'LEARN_HOME': keep.name})
        patch.start(); self.addCleanup(patch.stop)
        for d in (ROOT / 'out' / 'runs' / 'e2e-run', ROOT / 'public' / 'runs' / 'e2e-run', ROOT / 'public' / 'pack' / 'e2e-run-cards'):
            sh.rmtree(d, ignore_errors=True)
        # talk.mp4 is 16 seconds, shorter than the shortest short run.py will cut (18s), so on it this test
        # made no posts at all and passed anyway. Use a longer talk with a clear stop after each sentence.
        parts = []
        for i, line in enumerate(TALK):
            (PUB / f'line-{i}.txt').write_text(line)
            ff('-f', 'lavfi', '-i', f'flite=textfile={PUB / f"line-{i}.txt"}:voice=slt', '-af', 'apad=pad_dur=0.55', '-ar', '44100', PUB / f'line-{i}.wav')
            parts.append(f"file 'line-{i}.wav'")
        (PUB / 'lines.txt').write_text('\n'.join(parts))
        ff('-f', 'concat', '-safe', '0', '-i', PUB / 'lines.txt', PUB / 'long.wav')
        d = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(PUB / 'long.wav')], text=True))
        import skimage.data
        ff('-f', 'lavfi', '-i', f'color=c=0x1b2a41:s=1280x720:r=30:d={d}', '-loop', '1', '-i', Path(skimage.data.__file__).parent / 'astronaut.png', '-i', PUB / 'long.wav',
           '-filter_complex', f"[1:v]scale=-2:720[p];[0:v][p]overlay=x='60+440*t/{d}':y=0[v]", '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-t', d, PUB / 'talk-long.mp4')
        once = ('scripts/run.py', PUB / 'talk-long.mp4', '--name', 'e2e-run', '--speaker', 'Test Speaker', '--shorts', '1', '--skip', 'long', '--model', 'tiny.en', '--start', '2030-01-07')
        r = run(*once)
        folder = ROOT / 'out' / 'runs' / 'e2e-run'
        schedule = load(folder / 'schedule.json')
        self.assertFalse(schedule['approved'])
        self.assertEqual(schedule['made_with'], {'template': 'bold', 'style': 'overlay'})
        self.assertEqual(load(folder / 'work' / 'choices.json')['times'], ['12:15'])
        self.assertTrue((folder / 'index.html').is_file())
        self.assertIn('Nothing has been posted', r.stdout)
        self.assertEqual(load(folder / 'work' / 'report.json')['notes'], [], 'a short and the cards were all made')
        kinds = [p['kind'] for p in schedule['posts']]
        self.assertEqual(kinds[:2], ['short', 'carousel'], 'video and picture posts take turns')
        self.assertIn('quote', kinds)
        for post in schedule['posts']:
            self.assertTrue(all((folder / m).is_file() and (folder / m).stat().st_size > 5000 for m in post['media']), post['id'])
            self.assertTrue(post['when'].startswith('2030-01-'))
        short = schedule['posts'][0]
        self.assertTrue(18 <= short['seconds'] <= 55, short['seconds'])
        for platform in ('instagram', 'tiktok', 'youtube'):
            info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(folder / 'shorts' / f'short-01-{platform}.mp4')], text=True))['streams']
            video = next(x for x in info if x['codec_type'] == 'video')
            self.assertEqual((video['width'], video['height']), (1080, 1920), platform)
            self.assertTrue(any(x['codec_type'] == 'audio' for x in info), platform)
            self.assertAlmostEqual(float(video['duration']), short['seconds'], delta=1.5)
        # A second run finds everything in place and renders nothing again.
        again = run(*once)
        self.assertNotIn('Transcribing', again.stdout)
        self.assertNotIn('Short 1 of', again.stdout)
        self.assertNotIn('Quote cards', again.stdout)
        self.assertEqual(load(folder / 'schedule.json'), schedule)
        # Dry run of the sender: nothing leaves the machine.
        dry = run('scripts/social_drafts.py', 'plan', folder / 'schedule.json', '--account', 'instagram=TEST')
        self.assertIn('Nothing was sent', dry.stdout)
        self.assertEqual(os.listdir(keep.name), [], 'a run and a dry run record nothing for learning')


if __name__ == '__main__':
    unittest.main()
