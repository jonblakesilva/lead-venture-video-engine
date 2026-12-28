import argparse,json
from decimal import Decimal
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('ledger');a=p.parse_args()
rows=json.loads(Path(a.ledger).read_text());total=Decimal(0);unknown=0
for r in rows:
 if r.get('usd') is None:unknown+=1;continue
 amount=Decimal(str(r['usd']))
 if not amount.is_finite() or amount<0:raise ValueError('Invalid cost')
 total+=amount
print(json.dumps({'recorded_usd':str(total),'unknown_cost_entries':unknown,'note':'User supplied ledger, not provider billing verification'}))
