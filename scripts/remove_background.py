import argparse
from pathlib import Path
from PIL import Image
from rembg import remove,new_session
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('output');a=p.parse_args()
with Image.open(a.input) as im:result=remove(im.convert('RGBA'),session=new_session('u2net'))
with Path(a.output).open('xb') as f:result.save(f,format='PNG')
