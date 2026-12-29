import unittest,tempfile,json,subprocess,sys
from pathlib import Path
class Variants(unittest.TestCase):
 def test_thirty_jobs(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);src=root/'input.json';out=root/'jobs'
   src.write_text(json.dumps([{'name':f'clip-{i}','props':{'visuals':[]}} for i in range(10)]))
   subprocess.run([sys.executable,'scripts/variants.py',str(src),str(out)],check=True,cwd=Path(__file__).resolve().parents[1])
   batches=[json.loads(f.read_text()) for f in sorted(out.glob('jobs-*.json'))]
   self.assertEqual([len(b) for b in batches],[10,10,10])
   self.assertEqual(len({j['name'] for b in batches for j in b}),30)
if __name__=='__main__':unittest.main()
