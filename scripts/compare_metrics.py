"""Compare two chronological snapshots produced by library.py or research.py."""
import argparse
import json
from pathlib import Path

from library import references


def compare(before, after):
    old = {(row['creator'],row['id']):row for row in references(before)}
    results = []
    for row in references(after):
        creator, item = row['creator'],row['id']
        prior = old.pop((creator,item),None)
        result = dict(creator=creator,id=item,status='new')
        if prior:
            delta = {key:row[key]-prior[key] for key in ('views','likes','comments')}
            result.update(delta=delta,status='matched')
            if any(value<0 for value in delta.values()):
                result['status'] = 'decreased counts'
            elif prior['comparable'] and row['comparable']:
                if prior['engagement'] is not None and row['engagement'] is not None:
                    result['engagement_change_pp'] = round(
                        (row['engagement']-prior['engagement'])*100,4)
            else:
                result['status'] = 'not comparable'
        results.append(result)
    results.extend(dict(creator=c,id=i,status='missing') for c,i in old)
    return results


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('before',type=Path)
    p.add_argument('after',type=Path)
    a = p.parse_args()
    print(json.dumps(compare(json.loads(a.before.read_text()),json.loads(a.after.read_text())),indent=2))
