import json
from pathlib import Path
import sys
import tempfile
import unittest
import wave
sys.path.insert(0, 'scripts')
from assist import takes
from deck import build, EFFECTS
from letter import readable
from library import references, sounds, template


class Studio(unittest.TestCase):
    def test_review(self):
        plan = json.loads(Path('examples/estimate.json').read_text())
        plan['slides'][0]['headline'] = '</script><script>alert(1)</script>'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(plan,root)
            self.assertNotIn('</script><script>',(root/'review.html').read_text())
            copy = json.loads((root/'copy.json').read_text())
            self.assertEqual(copy['timeline'][-1]['end'],12)
            self.assertEqual(copy['email']['subject'],plan['slides'][0]['headline'])
            plan['approved'] = False
            with self.assertRaises(ValueError):
                build(plan,root)

    def test_presets(self):
        self.assertEqual(len(set(EFFECTS.values())),32)
        self.assertEqual(readable('#ffffff','#eeeeee'),'black')

    def test_review_only(self):
        data = json.loads(Path('examples/estimate.json').read_text())
        self.assertFalse(template(data)['approved'])
        data['slides'][1]['html'] = '<script>'
        with self.assertRaises(ValueError):
            template(data)

    def test_takes(self):
        words = [dict(text=t,start=i,end=i+.85) for i,t in enumerate(
            'Try a better question. Try a better question. Scratch that.'.split())]
        self.assertEqual([x['start'] for x in takes(words)],[0,8])

    def test_metrics(self):
        row = dict(creator='local',id='cut1',views=100,likes=5,comments=2)
        self.assertEqual(next(references([row]))['engagement'],.07)
        with self.assertRaises(ValueError):
            list(references([row,row]))

    def test_sounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cue in sounds(Path(tmp)):
                with wave.open(str(Path(tmp)/cue['path'])) as f:
                    self.assertGreater(f.getnframes(),3000)

    def test_research(self):
        from unittest.mock import patch
        from research import research
        rows = [dict(creator='A',id=str(i),views=100,likes=10 if i else 20,
                     comments=0,comparable=True) for i in range(7)]
        with tempfile.TemporaryDirectory() as tmp, patch('urllib.request.build_opener') as opener:
            root = Path(tmp)/'research'
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(rows).encode()
            research('https://example.org/feed',root)
            self.assertEqual(json.loads((root/'outliers.json').read_text())[0]['ratio'],2)

    def test_editor_drafts(self):
        from studio import validate
        plan = validate(json.loads(Path('examples/estimate.json').read_text()))
        self.assertFalse(plan['approved'])
        with tempfile.TemporaryDirectory() as tmp:
            build(plan,Path(tmp),draft=True)
            with self.assertRaises(ValueError):
                build(plan,Path(tmp))
        with self.assertRaises(ValueError):
            validate(dict(plan,seconds=0))
