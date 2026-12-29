import unittest,tempfile,subprocess,sys,json,os
from pathlib import Path
from PIL import Image
class MediaSmoke(unittest.TestCase):
 def test_carousel_and_quotes(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);font=os.environ.get('TEST_FONT','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
   brand='profiles/lead-venture.example.json'
   plan=d/'plan.json';plan.write_text(json.dumps({'approved':True,'style':'visual','slides':[{'headline':'A simple workflow','layout':'diagram','steps':['Record','Edit','Share']},{'headline':'Example result','layout':'stat','stat':'10','stat_source':'synthetic fixture'},{'headline':'Next steps','layout':'diagram','steps':['Review','Publish']}]}))
   subprocess.run([sys.executable,'scripts/carousel.py',str(plan),brand,str(d/'slides'),'--font',font],check=True,cwd=Path(__file__).resolve().parents[1])
   self.assertEqual(len(list((d/'slides').glob('*.png'))),3)
   plan.write_text(json.dumps({'quotes':[{'id':'test','quote':'Make useful content','source_excerpt':'Make useful content','approved':True}]}))
   subprocess.run([sys.executable,'scripts/quote_studio.py',str(plan),brand,str(d/'quotes'),'--font',font],check=True,cwd=Path(__file__).resolve().parents[1])
   self.assertEqual(len(list((d/'quotes').glob('*.png'))),6)
   for f in list((d/'slides').glob('*.png'))+list((d/'quotes').glob('*.png')):
    with Image.open(f) as im:
     self.assertEqual(im.size,(1080,1350));self.assertGreater(len(im.getcolors(2000000)),2)
if __name__=='__main__':unittest.main()
