import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('manifest');a=p.parse_args()
root=Path('public').resolve();errors=[]
for item in json.loads(Path(a.manifest).read_text()):
 path=(root/item['path']).resolve()
 if not path.is_relative_to(root) or not path.is_file():errors.append('Missing or unsafe path: '+item['path'])
 if not item.get('license') or not item.get('source') or item.get('approved') is not True:errors.append('Review rights: '+item['path'])
print('\n'.join(errors) if errors else 'Manifest checks passed; rights not independently verified')
raise SystemExit(bool(errors))
