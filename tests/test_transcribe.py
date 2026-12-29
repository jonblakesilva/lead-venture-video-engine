import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0,'scripts')
from cleanup import timeline
from transcribe import collect


class Transcript(unittest.TestCase):
    def test_review_flags(self):
        segment = SimpleNamespace(words=[
            SimpleNamespace(word=' Ask',start=0,end=.25,probability=.9),
            SimpleNamespace(word=' now',start=.24,end=.5,probability=.42),
            SimpleNamespace(word='.',start=.5,end=.5,probability=.9)])
        words,flags = collect([segment])
        self.assertEqual(words[1]['start'],.25)
        self.assertEqual(words[1]['text'],'now.')
        self.assertEqual([f['reason'] for f in flags],['overlap','low confidence','merged empty timestamp'])

    def test_no_speech(self):
        with self.assertRaises(ValueError):
            collect([])

    def test_caption_only_correction(self):
        src = dict(words=[dict(start=.1,end=.6,text='sample')])
        plan = dict(approved=True,keep=[dict(start=0,end=1)],
                    corrections=[dict(index=0,start=.1,original='sample',text='Sample!')])
        _,edited = timeline(plan,src,1)
        self.assertEqual(edited['words'][0],dict(start=.1,end=.6,text='Sample!'))
        self.assertEqual(src['words'][0]['text'],'sample')
        plan['corrections'][0]['start']=0
        with self.assertRaises(ValueError):
            timeline(plan,src,1)
