"""Compare every settled scene against its PNG, including color and text."""
import io
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageChops, ImageStat

folder = Path(sys.argv[1])
for slide in json.loads((folder/'copy.json').read_text())['timeline']:
    time = slide['end'] - .25
    png = subprocess.check_output(['ffmpeg','-v','error','-ss',str(time),'-i',folder/'film.mp4',
                                   '-frames:v','1','-f','image2pipe','-vcodec','png','-'])
    actual = Image.open(io.BytesIO(png)).convert('RGB')
    reference = Image.open(folder/slide['file']).convert('RGB')
    diff = ImageStat.Stat(ImageChops.difference(actual, reference))
    print(time, slide['file'], diff.rms)
    if actual.size != reference.size or max(diff.rms) > 14:
        raise SystemExit('Rendered frame differs from design')
