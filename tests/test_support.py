import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,'scripts')
from story import draft
from support import choose_slot, draw_card, local, plan, render, validate
from vertical import probe


def scene(text, start, end):
    parts = text.split()
    step = (end-start)/len(parts)
    words = [dict(text=t,start=start+i*step,end=start+(i+1)*step) for i,t in enumerate(parts)]
    return dict(text=text,start=start,end=end,words=words)


BRAND = json.loads(Path('profiles/website.json').read_text())
ASSET = dict(path='b.mp4',tags=['finished project'],source='local synthetic fixture',
             license='own fixture',approved=True)


class Visuals(unittest.TestCase):
    def test_match(self):
        timeline = dict(scenes=[scene('See the finished project.',0,2),
                                scene('Ask for an introduction.',4,6)])
        data = plan(timeline,[ASSET],7)
        self.assertEqual([s['kind'] for s in data['scenes']],['asset','connect'])
        self.assertFalse(data['approved'])
        data = plan(timeline,[dict(ASSET,approved=False)],7)
        self.assertEqual([s['kind'] for s in data['scenes']],['connect'])

    def test_boundaries(self):
        timeline = dict(scenes=[scene('This is finished',0,1),scene('Project ends',2,3)])
        self.assertFalse(plan(timeline,[ASSET],4)['scenes'])
        data = plan(dict(scenes=[scene('Done with the job.',0,2)]),[],5)
        self.assertLessEqual(data['scenes'][0]['end'],2)
        data['scenes'] *= 2
        with self.assertRaises(ValueError):
            validate(data,5,[],Path.cwd())

    def test_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                local(dict(ASSET,path=__file__),root)
            with self.assertRaises(ValueError):
                local(dict(ASSET,license='review required'),root)
            with self.assertRaises(ValueError):
                render(root/'v.mp4',dict(approved=False),{},BRAND,root/'out.mp4',False)

    def test_custom_cards(self):
        rules = json.loads(Path('examples/visual-cards.json').read_text())
        timeline = dict(scenes=[scene('Book a final inspection.',0,2)])
        data = plan(timeline,[],3,rules)
        self.assertEqual(data['scenes'][0]['label'],'Inspection')
        self.assertEqual(data['scenes'][0]['evidence'],'final inspection.')

    def test_animation(self):
        card = plan(dict(scenes=[scene('Ask for an introduction.',1,3)]),[],4)['scenes'][0]
        self.assertNotEqual(draw_card(card,.1,BRAND).tobytes(),draw_card(card,1,BRAND).tobytes())

    def test_card_moves_away_from_faces(self):
        self.assertEqual(choose_slot([(620,1250)]),274)
        self.assertEqual(choose_slot([(490,1100)]),226)
        self.assertEqual(choose_slot([(180,1000)]),1530)

    def test_story(self):
        data = dict(scenes=[scene('Where do we start?',0,2),scene('Review the edited video first.',2,4),
                            scene('Then save the approved version.',4,6)])
        proposal,evidence = draft(data)
        self.assertFalse(proposal['approved'])
        self.assertEqual(len(proposal['slides']),3)
        self.assertEqual(evidence[1]['start'],2)
        self.assertEqual(evidence[2]['excerpt'],data['scenes'][2]['text'])
        with self.assertRaises(ValueError):
            draft(dict(scenes=data['scenes'][1:]))

    def test_video_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name,color,freq in [('a','black',440),('b','red',880)]:
                subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i',f'color={color}:s=180x320:d=3:r=30',
                                '-f','lavfi','-i',f'sine=f={freq}:d=3','-shortest',root/(name+'.mp4')],check=True)
            data = plan(dict(scenes=[scene('finished project',.2,2.1)]),[ASSET],3)
            files = validate(data,3,[ASSET],root)
            data['approved'] = True
            out = root/'export.mp4'
            render(root/'a.mp4',data,files,BRAND,out,True)
            self.assertAlmostEqual(float(probe(out)['format']['duration']),3,delta=.05)
            for second,expected in [('1',True),('2.8',False)]:
                rgb = subprocess.check_output(['ffmpeg','-v','error','-ss',second,'-i',out,'-frames:v','1',
                                               '-vf','crop=100:50:130:170,scale=1:1','-f','rawvideo','-pix_fmt','rgb24','-'])
                self.assertEqual(rgb[0]>215,expected)
            def audio(path):
                return subprocess.check_output(['ffmpeg','-v','error','-i',path,'-map','0:a:0','-c:a','copy','-f','adts','-'])
            self.assertEqual(audio(out),audio(root/'a.mp4'))
