"""Independent grouped receipt timeline and Decimal costs for full fixed sample."""
import csv,gzip,itertools,datetime,math,json,bisect,statistics
from decimal import Decimal as D
from pathlib import Path
U=1_000_000
def timeline(path):
    t=[];e=[];p=[]
    with gzip.open(path,"rt") as f:
        for r,g in itertools.groupby(csv.DictReader(f),key=lambda x:x["local_timestamp"]):
            group=list(g)
            if len(group)==1:
                t.append(int(r));e.append(int(group[0]["timestamp"]));p.append(D(group[0]["price"]))
    return t,e,p
def prices(t,e,p,target,forward):
    if forward:
        lo=target+250000;hi=lo+30*U
        for i in range(bisect.bisect_right(t,lo),bisect.bisect_right(t,hi)):
            if lo<e[i]<=hi:return p[i]
    else:
        lo=target-30*U
        for i in reversed(range(bisect.bisect_left(t,lo),bisect.bisect_left(t,target))):
            if lo<=e[i]<target:return p[i]
def stats(y,m):
    day=f"{y}-{m:02}-01";path=Path("data")/(day+".csv.gz")
    if not path.exists():raise RuntimeError("incomplete")
    t,e,p=timeline(path)
    start=int(datetime.datetime(y,m,1,tzinfo=datetime.timezone.utc).timestamp())*U
    for h in range(2,23):
        at=start+h*3600*U
        x=prices(t,e,p,at-7200*U,False);z=prices(t,e,p,at,False)
        s=math.log(float(z)/float(x)) if x and z else None
        a=prices(t,e,p,at,True);b=prices(t,e,p,at+3600*U,True)
        yield s,a,b
train=[s for y in (2020,2021) for m in range(1,13) for s,_,_ in stats(y,m) if s is not None]
std=statistics.stdev(train);counts={"missing_signal":0,"cash":0,"closed":0,"no_entry":0,"unresolved":0}
tot=[D(0)]*4;positive=0
for y in (2022,2023):
 for m in range(1,13):
  for s,a,b in stats(y,m):
   status="missing_signal" if s is None else "cash" if s>-2*std else "no_entry" if a is None else "unresolved" if b is None else "closed"
   counts[status]+=1
   if status=="closed":
    vals=[b/a-1]+[(b/a)*(D(1)-D("0.0002"))*(D(1)-D(f)/10000)/((D(1)+D("0.0002"))*(D(1)+D(f)/10000))-1 for f in (10,38,80)]
    positive+=vals[0]>0;tot=[a+b for a,b in zip(tot,vals)]
result=json.loads(Path("aggregates.json").read_text());ev=result["eval"]
assert len(train)==result["train_valid"] and abs(std-result["sigma_log"])<1e-15
assert all(ev[k]==v for k,v in counts.items()) and ev["positive_gross_closed"]==positive
for field,x in zip(("gross","net10","net38","net80"),tot):
    assert abs(float(x*10000/counts["closed"])-ev["closed_only_mean_bps"][field])<1e-10
print(json.dumps({"independent_slots":504,"training_slots":504,"training_valid":len(train),"status_counts":counts,"positive_closed":positive,"closed_mean_bps":[float(x*10000/counts["closed"]) for x in tot],"agreement":"all aggregate counts and exact Decimal closed means matched"},sort_keys=True))
