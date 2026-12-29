"""Alternate receipt-group scan and Decimal arithmetic, first sample only."""
import csv,gzip,itertools,datetime,json
from decimal import Decimal as D
from statistics import mean
from analysis import load,attempt
day="2024-01-01"
meta=next(json.loads(x) for x in open("acquisition.jsonl") if json.loads(x)["day"]==day)
with gzip.open("data/"+day+".csv.gz","rt") as f:
    groups=[]
    for receipt,g in itertools.groupby(csv.DictReader(f),key=lambda x:x["local_timestamp"]):
        group=list(g)
        if len(group)==1:
            x=group[0];groups.append((int(receipt),int(x["timestamp"]),D(x["price"])))
start=int(datetime.datetime(2024,1,1,tzinfo=datetime.timezone.utc).timestamp())*1_000_000
def select(t):
    threshold=t+250_000
    return next((p for r,e,p in groups if threshold<r<=threshold+30_000_000 and threshold<e<=threshold+30_000_000),None)
d=load(meta);count={"closed":0,"no_entry":0,"unresolved":0};sums=[D(0)]*4
for k in range(96):
    t=start+k*900_000_000;a,b=select(t),select(t+60_000_000)
    expected="no_entry" if a is None else "unresolved" if b is None else "closed"
    actual,values=attempt(d,t,60_000_000)
    assert actual==expected;count[actual]+=1
    if actual=="closed":
        ref=[b/a-1]+[(b/a)*(D(1)-D("0.0002"))*(D(1)-D(fee)/10000)/((D(1)+D("0.0002"))*(D(1)+D(fee)/10000))-1 for fee in (10,38,80)]
        assert all(abs(float(r)-v)<5e-16 for r,v in zip(ref,values))
        sums=[x+y for x,y in zip(sums,ref)]
print(json.dumps({"sample":day,"independent_slots":96,"attempt_counts":count,"closed_mean_bps":[float(x*10000/count["closed"]) for x in sums],"method":"independent linear unique-receipt grouping; exact Decimal arithmetic; 96 status/fill comparisons matched"},sort_keys=True))
