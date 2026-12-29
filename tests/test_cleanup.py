import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0,'scripts')
from cleanup import prepare, timeline, mobile
from retakes import flags, semantic
from vertical import probe, render


def words(text):
    return [dict(text=w,start=i*.25,end=i*.25+.22) for i,w in enumerate(text.split())]


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.plan = dict(approved=True,keep=[dict(start=0,end=.5),dict(start=1,end=1.5)])
        self.transcript = dict(words=words('Keep this. Um um And this.'))

    def test_clock(self):
        segments, edited = timeline(self.plan,self.transcript,1.5)
        self.assertEqual([w['text'] for w in edited['words']],['Keep','this.','And','this.'])
        self.assertEqual(edited['words'][2]['start'],.5)
        self.assertEqual(segments[-1]['end'],1)

    def test_approval_and_bounds(self):
        for plan in (dict(self.plan,approved=False),dict(approved=True,keep=[]),
                     dict(approved=True,keep=[dict(start=.12,end=.5)]),
                     dict(approved=True,keep=self.plan['keep'][::-1])):
            with self.assertRaises(ValueError):
                timeline(plan,self.transcript,1.5)

    def test_restarts(self):
        text = words('Uh we could we could try this. Dammit.')
        reasons = {f['reason'] for f in flags(text)}
        self.assertTrue({'filler','repeated phrase','possible outtake'} <= reasons)
        self.assertFalse(list(flags(words('We can finish this today.'))))

    def test_cut_and_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            src = folder/'source.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=180x320:d=1.5:r=30',
                            '-f','lavfi','-i','sine=d=1.5','-shortest',src],check=True)
            cut = folder/'cut'
            transcript = prepare(src,self.plan,self.transcript,cut)
            mark = folder/'mark.png'
            Image.new('RGB',(100,50),'blue').save(mark)
            render(cut/'edited.mkv',transcript,cut/'review',
                   json.loads(Path('profiles/website.json').read_text()),mark=mark)
            mobile(cut/'review')
            self.assertEqual(probe(cut/'review/mobile.mp4')['streams'][0]['width'],720)
            captions = (cut/'review/captions.srt').read_text()
            self.assertNotIn('Um',captions)
            self.assertIn('00:00:00,500',captions)
            self.assertAlmostEqual(float(probe(cut/'review/short.mp4')['format']['duration']),1,delta=.06)


if os.environ.get('RETAKE_MODEL'):
    class LocalModel(unittest.TestCase):
        def test_paraphrase(self):
            text = words('Please call us to book a free estimate. Give us a call to schedule your free estimate. My truck needs new tires.')
            suggestions = list(semantic(text,Path(os.environ['RETAKE_MODEL'])))
            self.assertEqual(len(suggestions),1)
            self.assertEqual(suggestions[0]['compareStart'],2)
