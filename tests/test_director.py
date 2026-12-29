from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,'scripts')
from director import compose, decide, local, validate
from vertical import probe
from direction import directions


class Director(unittest.TestCase):
    def test_handoff(self):
        quiet,voice = -120,-20
        a = [voice]*90+[quiet]*140+[voice]*95
        b = [quiet]*90+[voice]*140+[quiet]*95
        shots = decide([a,b],6.5)
        self.assertEqual([s['camera'] for s in shots],[0,1,0])
        self.assertEqual([s['start'] for s in shots],[0,1.8,4.6])

    def test_noise_and_overlap(self):
        a = [-120]*90+[-20]*100+[-120]*60
        b = [-120]*50+[-12]*8+[-120]*32+[-18]*100+[-120]*60
        self.assertEqual(decide([a,b],5),[dict(camera=0,start=0)])
        self.assertEqual(decide([[-90]*100,[-21]*100],2),[dict(camera=1,start=0)])

    def test_guardrails(self):
        plan = dict(cameras=[{}],shots=[dict(camera=0,start=0,zoom=3)])
        with self.assertRaises(ValueError):
            validate(plan,5)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                local(Path(tmp),__file__)
            with self.assertRaises(ValueError):
                compose(plan,Path(tmp),Path(tmp)/'file.mp4')

    def test_direction(self):
        plan = dict(cameras=[{},{}],approved=True,duration=12,
                    shots=[dict(camera=0,start=0),dict(camera=1,start=7)])
        words = [dict(start=i,end=i+.9,text=t) for i,t in enumerate(
            'What comes next? Review the edits. Keep the original soundtrack.'.split())]
        variants = list(directions(plan,words))
        self.assertEqual(len(variants),3)
        self.assertEqual(variants[0]['shots'][1]['reason'],'answer')
        for proposal in variants:
            self.assertFalse(proposal['approved'])
            self.assertIn(dict(camera=1,start=7),proposal['shots'])
        self.assertEqual(len(plan['shots']),2)

    def test_picture_switch_master_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for color,hz in [('red',440),('blue',880)]:
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color={color}:s=180x320:d=2:r=30',
                                '-f','lavfi','-i',f'sine=f={hz}:d=2','-shortest',root/(color+'.mp4')],check=True)
            plan = dict(cameras=[dict(video='red.mp4'),dict(video='blue.mp4')],duration=2,
                        shots=[dict(camera=0,start=0),dict(camera=1,start=1,zoom=1.1)])
            output = root/'preview.mp4'
            compose(plan,root,output,preview=True)
            self.assertEqual(probe(output)["streams"][0]["avg_frame_rate"],"30/1")
            frames = subprocess.check_output(['ffmpeg','-v','error','-i',output,'-vf','fps=1,scale=1:1',
                                              '-f','rawvideo','-pix_fmt','rgb24','-'])
            self.assertEqual(len(frames),6)
            self.assertGreater(frames[0],220)
            self.assertGreater(frames[5],220)
            samples = subprocess.check_output(['ffmpeg','-v','error','-ss','1.2','-i',output,'-t','0.5',
                                               '-ar','16000','-ac','1','-f','u8','-'])
            cycles = sum(a<128<=b for a,b in zip(samples,samples[1:]))
            self.assertAlmostEqual(cycles,220,delta=5)
