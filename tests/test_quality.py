import json, tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw
from helpers import HAS_FFMPEG, ROOT, make_video, run
import design_qa, qc, white_label


def card(size=(1080, 1350), bg='#111827'):
    im = Image.new('RGB', size, bg)
    d = ImageDraw.Draw(im)
    d.rectangle((size[0] * 0.2, size[1] * 0.35, size[0] * 0.8, size[1] * 0.6), fill='#ffffff')
    return im, d


class DesignQA(unittest.TestCase):
    def issues(self, im):
        with tempfile.TemporaryDirectory() as d:
            im.save(Path(d) / 'x.png')
            return [i['check'] for i in design_qa.check_image(Path(d) / 'x.png')['issues']]

    def test_clean_card_passes(self):
        self.assertEqual(self.issues(card()[0]), [])

    def test_blank_odd_size_and_safe_zone_are_flagged(self):
        self.assertEqual(self.issues(Image.new('RGB', (1080, 1350), '#111827')), ['blank'])
        self.assertIn('size', self.issues(card((1000, 1000))[0]))
        im, d = card((1080, 1920))
        self.assertEqual(self.issues(im), [])
        for x in range(60, 1020, 14):
            d.line((x, 1700, x, 1880), fill='#ffffff', width=4)
        self.assertIn('safe-zone', self.issues(im))

    def test_brand_contrast(self):
        self.assertEqual(design_qa.check_brand(json.loads((ROOT / 'brand.config.json').read_text())['colors']), [])
        bad = design_qa.check_brand({'background': '#111827', 'foreground': '#1f2937', 'accent': '#f59e0b'})
        self.assertEqual([i['level'] for i in bad], ['fail'])
        self.assertAlmostEqual(design_qa.contrast('#000000', '#ffffff'), 21, places=1)

    def test_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            card()[0].save(Path(d) / 'ok.png')
            self.assertEqual(run('scripts/design_qa.py', d, '--brand', ROOT / 'brand.config.json').returncode, 0)
            Image.new('RGB', (1080, 1080), '#000000').save(Path(d) / 'blank.png')
            self.assertEqual(run('scripts/design_qa.py', d, check=False).returncode, 1)


class WhiteLabel(unittest.TestCase):
    def test_profile_is_built_and_activated_in_a_copy(self):
        profile = white_label.build('Acme Roofing', '#e11d48', cta='Call today')
        self.assertEqual(profile['id'], 'acme-roofing')
        with tempfile.TemporaryDirectory() as d:
            config = white_label.activate(profile, Path(d))
            saved = json.loads((Path(d) / 'brand.config.json').read_text())
            self.assertEqual((saved['name'], saved['colors']['accent'], saved['fonts']['mono']), ('Acme Roofing', '#e11d48', 'JetBrains Mono'))
            self.assertEqual((saved['logo'], saved['url']), ('', ''))
            self.assertEqual(set(config), set(json.loads((ROOT / 'brand.config.json').read_text())))

    def test_unreadable_or_invalid_colors_are_refused(self):
        with self.assertRaises(ValueError):
            white_label.build('Acme', '#151b2a')
        with self.assertRaises(ValueError):
            white_label.build('Acme', 'orange')
        with self.assertRaises(ValueError):
            white_label.build('Acme', '#e11d48', background='#ffffff', foreground='#f5f5f5')

    def test_source_has_no_hard_coded_brand(self):
        for path in (ROOT / 'src').rglob('*.ts*'):
            self.assertNotRegex(path.read_text().lower(), r'lead venture', path.name)


@unittest.skipUnless(HAS_FFMPEG, 'ffmpeg not installed')
class VideoQC(unittest.TestCase):
    def test_report_flags_size_and_silence(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make_video(d / 'ok.mp4', seconds=3)
            good = qc.review(d / 'ok.mp4', '320x180')
            self.assertTrue(good['passed'] and good['has_audio'])
            self.assertFalse(qc.review(d / 'ok.mp4', '1080x1920')['passed'])
            make_video(d / 'silent.mp4', seconds=3, volume=0)
            self.assertIn('silent', json.dumps(qc.review(d / 'silent.mp4')['issues']))
            self.assertEqual(run('scripts/qc.py', d / 'ok.mp4', d / 'review', '--expect', '320x180').returncode, 0)
            self.assertTrue(list((d / 'review').glob('frame-*.jpg')) and (d / 'review' / 'report.json').is_file())


if __name__ == '__main__':
    unittest.main()
