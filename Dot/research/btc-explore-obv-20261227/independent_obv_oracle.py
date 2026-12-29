"""Independent Decimal replay of all four Stage 1 controls on first preselected sample only."""
import gzip,csv,json
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal
root=Path(__file__).resolve().parent.parent
p=root/'btc-explore-tardis-kraken-20261227/data/2024-01-01.csv.gz'
zero=Decimal(0);start=int(datetime(2024,1,1,tzinfo=timezone.utc).timestamp())*1000000;step=600000000
buckets=[[] for _ in range(144)];ids=set()
with gzip.open(p,'rt') as f:
 for row in csv.DictReader(f):
  if row['id'] and row['id'] in ids:continue
  if row['id']:ids.add(row['id'])
  u=int(row['local_timestamp'])-start
  assert 0<=u<144*step and row['symbol']=='XBT/USD' and row['exchange']=='kraken'
  buckets[u//step].append((u%step,Decimal(row['price']),Decimal(row['amount']),row['side']))
close=[b[-1][1] for b in buckets]
svol=[sum((q if s=='buy' else -q for _,_,q,s in b),zero) for b in buckets]
vol=[sum((q for _,_,q,_ in b),zero) for b in buckets]
ob=[zero];cv=[svol[0]]
for j in range(1,144):ob.append(ob[-1]+(vol[j] if close[j]>=close[j-1] else -vol[j]));cv.append(cv[-1]+svol[j])
book={'obv':ob,'cvd':cv,'price_ma':close}
expected=json.loads((Path(__file__).resolve().parent/'result.json').read_text())['days'][0]['strategies']
for n in ['obv','cvd','price_ma','long']:
 for fee in [10,38,80]:
  commission=Decimal(fee)/10000;concession=Decimal(2)/10000;cash=Decimal(100000);shares=zero;entries=miss=0
  for i in range(24,144):
   signal=(n=='long' or 4*sum(book[n][i-6:i])>sum(book[n][i-24:i])) and i<143
   prices=[p for ts,p,_,_ in buckets[i] if 250000<=ts<=10000000];price=prices[0] if prices else None
   if signal and shares==0:
    if price is None:miss+=1;continue
    shares=Decimal(1000)/price;cash-=shares*price*(1+concession)*(1+commission);entries+=1
   elif not signal and shares>0:
    if price is None:miss+=1;continue
    cash+=shares*price*(1-concession)*(1-commission);shares=zero
  e=expected[n][str(fee)]
  assert bool(shares==zero)==e['gradable'] and entries==e['entries'] and miss==e['missed']
  if shares==zero:assert abs(float(cash-100000)-e['net_usd'])<1e-8
print('PASS independent Decimal calculation, 12 strategy-cost cases on preselected January sample.')