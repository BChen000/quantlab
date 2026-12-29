"""Frozen sample arithmetic, local immutable inputs only."""
import bisect,csv,gzip,hashlib,statistics as st,math,json
from pathlib import Path
from datetime import datetime,timezone
from dataclasses import dataclass
U=1_000_000; LAT=250_000; MAX=30*U
FEES=(10,38,80); FIELDS=("gross","net10","net38","net80")
@dataclass(frozen=True)
class Day:
    start:int
    receipt:tuple
    exchange:tuple
    price:tuple
    def unique(self,i):
        return (i==0 or self.receipt[i]!=self.receipt[i-1]) and (i+1==len(self.receipt) or self.receipt[i]!=self.receipt[i+1])
    def prior(self,t):
        i=bisect.bisect_left(self.receipt,t)-1
        while i>=0 and self.receipt[i]>=t-MAX:
            if t-MAX<=self.exchange[i]<t and self.unique(i):return self.price[i]
            i-=1
        return None
    def next(self,t):
        threshold=t+LAT;i=bisect.bisect_right(self.receipt,threshold)
        while i<len(self.receipt) and self.receipt[i]<=threshold+MAX:
            if threshold<self.exchange[i]<=threshold+MAX and self.unique(i):return self.price[i]
            i+=1
        return None

def load(row):
    path=Path("data")/(row["day"]+".csv.gz")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=row["sha256"]:raise ValueError("hash mismatch")
    start=int(datetime.fromisoformat(row["day"]).replace(tzinfo=timezone.utc).timestamp())*U
    r=[];e=[];p=[]
    with gzip.open(path,"rt",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=["exchange","symbol","timestamp","local_timestamp","id","side","price","amount"]:raise ValueError("schema mismatch")
        for x in reader:
            a,b=int(x["local_timestamp"]),int(x["timestamp"])
            price,amount=float(x["price"]),float(x["amount"])
            if x["exchange"]!="kraken" or x["symbol"] not in ("XBT/USD","XBT-USD") or not (math.isfinite(price) and price>0 and math.isfinite(amount) and amount>0) or not start<=a<start+86400*U or (r and a<r[-1]):
                raise ValueError("invalid row")
            r.append(a);e.append(b);p.append(price)
    return Day(start,tuple(r),tuple(e),tuple(p))
def closed(a,b):
    return (b/a-1,*(b*(1-0.0002)*(1-f/10_000)/(a*(1+0.0002)*(1+f/10_000))-1 for f in FEES))
ZERO=(0.,)*4
def attempt(day,t,horizon,active=True):
    if not active:return "cash",ZERO
    a=day.next(t)
    if a is None:return "no_entry",ZERO
    b=day.next(t+horizon)
    if b is None:return "unresolved",None
    return "closed",closed(a,b)
def summary(rows):
    counts={k:sum(s==k for s,v in rows) for k in ("closed","no_entry","unresolved","cash","missing_signal","missing_day")}
    known=[v for _,v in rows if v is not None]
    complete=[v for s,v in rows if s=="closed"]
    avg=lambda vals:dict(zip(FIELDS,[st.fmean(x[i] for x in vals)*10000 if vals else None for i in range(4)]))
    return {"planned":len(rows),**counts,"known_count":len(known),"positive_gross_closed":sum(v[0]>0 for v in complete),
            "known_only_mean_bps":avg(known),"closed_only_mean_bps":avg(complete),
            "all_planned_mean_bps":avg(known) if len(known)==len(rows) else None}
def run():
    records=[json.loads(l) for l in Path("acquisition.jsonl").read_text().splitlines()]
    rows={r["day"]:r for r in records if r["status"]==200}
    days=[];errors={};coverage=[]
    for m in range(1,13):
        date=f"2024-{m:02}-01"
        try:
            d=load(rows[date]);days.append(d)
            coverage.append({"day":date,"rows":len(d.price),"future_exchange_vs_receipt":sum(e>r for e,r in zip(d.exchange,d.receipt)),"same_receipt_rows":sum(not d.unique(i) for i in range(len(d.price)))})
        except (KeyError,ValueError,OSError) as exc:
            days.append(None);errors[date]=type(exc).__name__
    a=[];b=[]
    for d in days:
        for k in range(96):
            if d is None:
                a.append(("missing_day",None));b.append(("missing_day",None));continue
            t=d.start+k*900*U
            a.append(attempt(d,t,60*U));b.append(attempt(d,t+300*U,60*U))
    paired=[("closed",tuple(x-y for x,y in zip(v,w))) if v is not None and w is not None else ("unresolved",None) for (_,v),(_,w) in zip(a,b)]
    def shock(d,t):
        x,y=d.prior(t-7200*U),d.prior(t)
        return math.log(y/x) if x is not None and y is not None else None
    calib=[shock(d,d.start+h*3600*U) for d in days[:6] if d is not None for h in range(2,23)]
    valid=[x for x in calib if x is not None]
    sigma=st.stdev(valid) if all(d is not None for d in days[:6]) and len(valid)>1 else None
    c=[];triggered=0
    for d in days[6:]:
        for h in range(2,23):
            if d is None:c.append(("missing_day",None));continue
            t=d.start+h*3600*U
            s=shock(d,t)
            if s is None or sigma is None:c.append(("missing_signal",ZERO));continue
            signal=s<=-2*sigma;triggered+=int(signal)
            c.append(attempt(d,t,3600*U,signal))
    out={"scope":"exploratory trade-price proxy, not executable or holdout","days":len([d for d in days if d is not None]),"coverage":coverage,"errors":errors,
         "quarter_hour":summary(a),"shift_plus_5m":summary(b),"paired_known_difference":summary(paired),
         "shock":{"calibration_valid":len(valid),"calibration_planned":126,"sigma_log":sigma,"triggered":triggered,**summary(c)}}
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":run()
