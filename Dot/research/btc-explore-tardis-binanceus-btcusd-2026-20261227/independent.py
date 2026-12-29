"""Independent first date grouping, exact Decimal calculations, QH and MA."""
import csv,gzip,itertools,datetime,bisect,json
from decimal import Decimal as D
from study import load,closes,ma,qh,WINDOW
day="2026-05-01"; start=int(datetime.datetime(2026,5,1,tzinfo=datetime.timezone.utc).timestamp())*1000000
meta={(r["day"],r["kind"]):r for r in (json.loads(l) for l in open("acquisition.jsonl"))}
def groups(kind):
 with gzip.open("data/"+day+"-"+kind+".csv.gz","rt") as f:
  for key,g in itertools.groupby(csv.DictReader(f),key=lambda r:r["local_timestamp"]):
   rows=list(g);yield int(key),rows[0] if len(rows)==1 else None
bars=[None]*144
for t,row in groups("trades"):
 if row:
  e=int(row["timestamp"]);p=D(row["price"]);a=D(row["amount"])
  k=(t-start)//600000000
  if p>0 and a>0 and e<=t and (e-start)//600000000==k:bars[k]=p
quotes=list(groups("quotes"));qt=[t for t,_ in quotes]
def lookup(t):
 at=t+250000;i=bisect.bisect_left(qt,at)-1
 if i<0 or at-qt[i]>1000000:return None
 row=quotes[i][1]
 if not row:return None
 e=int(row["timestamp"])
 if e>qt[i] or at-e>1000000:return None
 try:
  a,p,b,q=map(D,(row["ask_amount"],row["ask_price"],row["bid_price"],row["bid_amount"]))
  if min(a,p,b,q)<=0 or b>=p:return None
  return a,p,b,q
 except ArithmeticError:return None
def fill(cash,held,t,buy):
 quote=lookup(t)
 if quote is None:return cash,held
 a,p,b,q=quote;fee=D("0.00025")
 if buy:
  want=cash/(p*(1+fee));x=min(a/D(10),want)
  return (D(0) if x==want else cash-x*p-x*p*fee),held+x
 x=min(held,q/D(10));return cash+x*b*(1-fee),held-x
_,tt,tp,_=load(meta[(day,"trades")]);_,tq,rq,_=load(meta[(day,"quotes")])
assert bars==closes(start,tt,tp)
for band in (False,True):
 cash=D(1000);held=D(0);target=False
 for k in range(24,143):
  w=bars[k-24:k]
  if None in w:continue
  fast=sum(w[-6:])/6;slow=sum(w)/24
  if not band:target=fast>slow
  elif fast>slow*D("1.005"):target=True
  elif fast<slow*D(".995"):target=False
  if (target and cash>0) or (not target and held>0):cash,held=fill(cash,held,start+k*WINDOW,target)
 if held:cash,held=fill(cash,held,start+143*WINDOW,False)
 expected=ma(start,bars,tq,rq,D("2.5"),D(0),band)
 assert abs(float(held)-expected["residual_lots"])<1e-15
 if not held:assert abs(float((cash/1000-1)*10000)-expected["return_bps"])<1e-10
for shift in (0,300):
 results=qh(start,tq,rq,D("2.5"),D(0),shift)
 for k,actual in enumerate(results):
  t=start+(k*900+shift)*1000000
  c,h=fill(D(1000),D(0),t,True)
  if h:c,h=fill(c,h,t+60000000,False)
  assert abs(float(h)-actual["residual_lots"])<1e-15
  if not h:assert abs(float((c/1000-1)*10000)-actual["return_bps"])<1e-10
print("Independent grouped quote/trade lookup, exact Decimal checks: 144 trade closes, 2 MA day paths and 192 QH opportunities matched; no fill/freshness/terminal residual disagreements.")
