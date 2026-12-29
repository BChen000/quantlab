"""Independent first-day endpoint and strategy verification using grouped scan."""
import json,datetime,math,itertools,statistics
from decimal import Decimal as D
import pyarrow.parquet as pq
import study
U=10**9;day="2026-11-09"
recs={x["file"]:x for x in map(json.loads,open("acquisition.jsonl")) if x["status"]==200}
start,rows,times,prefix,_=study.load(day,recs)
raw={}
for h in range(24):
 p=f"data/{day}T{h:02}.parquet"
 for x in pq.read_table(p,columns=["received_time","trade_id","trade_time","price","quantity"]).to_pylist():
  i=x["trade_id"];r=x["received_time"];e=x["trade_time"]*10**6
  if i in raw:continue
  raw[i]=(r,i,e,D(x["price"]))
accepted=sorted((x for x in raw.values() if x[2]<=x[0]),key=lambda x:(x[0],x[1]))
assert len(accepted)==len(rows)
single=[]
for _,it in itertools.groupby(accepted,key=lambda x:x[0]):
 g=list(it)
 if len(g)==1:single.append(g[0])
def before(t):return next((x for x in reversed(single) if t-30*U<=x[0]<t and t-30*U<=x[2]<t),None)
def after(t):
 t+=250000000
 return next((x for x in single if t<x[0]<=t+30*U and t<x[2]<=t+30*U),None)
def contiguous(a,b):
 if a is None or b is None:return False
 z=[x[1] for x in accepted if (a[0],a[1])<=(x[0],x[1])<=(b[0],b[1])]
 return all(y==x+1 for x,y in zip(z,z[1:]))
cnt=0
for h in range(2,21,2):
 t=start+h*3600*U
 p,q=before(t),before(t-900*U)
 hi=[x for x in accepted if t-4500*U<=x[0]<t-900*U]
 valid=[x for x in hi if t-4500*U<=x[2]<t-900*U]
 bins={(x[0]-(t-4500*U))//(300*U) for x in valid if (x[0]-(t-4500*U))//(300*U)==(x[2]-(t-4500*U))//(300*U)}
 signal=bool(p[3]>max(x[3] for x in valid) and math.log(float(p[3]/q[3]))>=.0025) if hi and p and q and len(bins)==12 and contiguous(hi[0],p) else None
 assert study.detect(rows,times,prefix,t)==signal
 a,b=after(t),after(t+7200*U)
 status="no_entry" if a is None else "unresolved" if b is None or not contiguous(a,b) else "closed"
 got,values=study.attempt(rows,times,prefix,t);assert got==status
 if status=="closed":
  ref=[b[3]/a[3]-1]+[b[3]*(1-D(".0002"))*(1-D(f)/10000)/(a[3]*(1+D(".0002"))*(1+D(f)/10000))-1 for f in (10,38,80)]
  assert all(abs(float(x)-y)<1e-14 for x,y in zip(ref,values))
 cnt+=1
print(json.dumps({"independent_slots":cnt,"match":"first day complete independent grouping/scan, strict continuity, signal and Decimal baseline outcomes matched"}))
