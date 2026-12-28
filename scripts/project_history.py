import argparse,json,datetime,shutil
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('history');a=p.parse_args()
src=Path(a.plan);json.loads(src.read_text());out=Path(a.history);out.mkdir(parents=True,exist_ok=True)
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
dest=out/(stamp+'.json');shutil.copyfile(src,dest);print(dest)
