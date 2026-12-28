import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from design_layers import render
class Layers(unittest.TestCase):
 def test_gradient_and_panel(self):
  p={'approved':True,'layers':[{'type':'gradient','x':0,'y':0,'w':1080,'h':1350,'from':'background','to':'accent'},{'type':'panel','x':100,'y':100,'w':200,'h':200,'color':'foreground'}]}
  b={'colors':{'background':'#000000','accent':'#00ff00','foreground':'#ffffff'}}
  im=render(p,b,'unused','public')
  self.assertEqual(im.getpixel((200,200)),(255,255,255))
  self.assertNotEqual(im.getpixel((0,0)),im.getpixel((0,1349)))
 def test_bounds(self):
  with self.assertRaises(ValueError):render({'approved':True,'layers':[{'type':'panel','x':-1,'y':0,'w':20,'h':20}]},{'colors':{'background':'#000000'}},'unused','public')
