import json,subprocess,tempfile,unittest,sys
from pathlib import Path
class Clips(unittest.TestCase):
 def test_windows(self):
  with tempfile.TemporaryDirectory() as d:
   src=Path(d)/'words.json';dst=Path(d)/'clips.json'
   src.write_text(json.dumps({'words':[{'text':'word.' if i%10==9 else 'word','start':i,'end':i+.8} for i in range(120)]}))
   subprocess.run([sys.executable,'scripts/clip_candidates.py',str(src),str(dst),'--min','20','--max','40'],check=True,cwd=Path(__file__).resolve().parents[1])
   clips=json.loads(dst.read_text())['candidates'];self.assertTrue(clips)
   for c in clips:
    self.assertGreaterEqual(c['end']-c['start'],20);self.assertLessEqual(c['end']-c['start'],40);self.assertFalse(c['approved'])
if __name__=='__main__':unittest.main()
