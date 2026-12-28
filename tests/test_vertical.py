import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,'scripts')
from compare_metrics import compare
from vertical import captions, layout, render, stamp, probe


class Vertical(unittest.TestCase):
    def test_timing(self):
        words = [dict(text='Test',start=0,end=.1+.2),dict(text='again',start=.3,end=.8)]
        self.assertEqual(captions(words,1)[0]['text'],'Test again')
        words[1]['start']=.22
        with self.assertRaises(ValueError):
            captions(words,1)
        self.assertEqual(stamp(59.9999,True),'00:01:00,000')

    def test_plain_text(self):
        for text in ('',r'{\pos(0,0)}','<script>'):
            with self.assertRaises(ValueError):
                captions([dict(text=text,start=0,end=1)],1)
        with self.assertRaises(ValueError):
            layout('M'*80)

    def test_breaks(self):
        words = [dict(text=t,start=i*.22,end=(i+1)*.22)
                 for i,t in enumerate('We can finish this project with a simple checklist.'.split())]
        scenes = captions(words,2)
        self.assertEqual(len(scenes),2)
        self.assertTrue(all(s['end']-s['start']>.75 for s in scenes))
        self.assertTrue(scenes[-1]['text'].endswith('a simple checklist.'))

    def test_media_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'fixture.mp4'
            out = Path(tmp)/'result'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=480x360:d=0.6',
                            '-f','lavfi','-i','sine=d=0.6','-shortest',src],check=True)
            render(src,dict(words=[dict(text='Review',start=0,end=.55)]),out,
                   json.loads(Path('profiles/lead-venture.example.json').read_text()))
            self.assertIn('Review',(out/'review.html').read_text())
            self.assertIn('Review',(out/'captions.srt').read_text())
            self.assertEqual(len(probe(out/'short.mp4')['streams']),2)
            pixels = subprocess.check_output(['ffmpeg','-v','error','-ss','0.3',
                '-i',out/'short.mp4','-frames:v','1','-vf','crop=800:160:120:1320',
                '-pix_fmt','gray','-f','rawvideo','-'])
            self.assertGreater(sum(v>110 for v in pixels),500)

    def test_compare(self):
        row = dict(creator='studio',id='edit1',views=100,likes=5,comments=1,comparable=True)
        change = compare([row],[dict(row,views=200,likes=15)])[0]
        self.assertEqual(change['engagement_change_pp'],2)
        self.assertEqual(compare([row],[dict(row,views=0)])[0]['status'],'decreased counts')
        self.assertEqual(compare([row],[dict(row,creator='other')])[1]['status'],'missing')
