import pyarrow.parquet as pq
import pathlib,hashlib,json,datetime,bisect,math,statistics as st,collections,random
U=10**9;LAT=250_000_000;AGE=30*U
FEES=(10,38,80);ZERO=(0.,)*4
P=pathlib.Path
def load(date,records):
    start=int(datetime.datetime.fromisoformat(date).replace(tzinfo=datetime.timezone.utc).timestamp())*U
    rows=[];stats=collections.Counter();ids={}
    for h in range(24):
        name=f"{date}T{h:02}.parquet";rec=records.get(name)
        if rec is None:raise ValueError("missing file")
        p=P("data")/name
        if hashlib.sha256(p.read_bytes()).hexdigest()!=rec["sha256"]:raise ValueError("hash mismatch")
        tab=pq.read_table(p,columns=["received_time","event_time","symbol","trade_id","price","quantity","trade_time"])
        raw=tab.to_pydict()
        last=-1
        for r,e,s,i,p,q,t in zip(*(raw[k] for k in ("received_time","event_time","symbol","trade_id","price","quantity","trade_time"))):
            stats["rows"]+=1
            if s!="BTC/USD" or not start+h*3600*U<=r<start+(h+1)*3600*U or e!=t:raise ValueError("schema or UTC hour mismatch")
            if r<last:stats["receipt_order_inversions"]+=1
            last=r
            e*=10**6
            price,qty=float(p),float(q)
            if not math.isfinite(price) or price<=0 or not math.isfinite(qty) or qty<=0:raise ValueError("bad quantity or price")
            content=(e,p,q)
            if i in ids:
                if ids[i]!=content:raise ValueError("conflicting duplicate ID")
                stats["duplicate_ids"]+=1;continue
            ids[i]=content
            if e>r:stats["future_exchange"]+=1;continue
            rows.append((r,i,e,price))
    rows.sort(key=lambda x:(x[0],x[1]))
    if not rows:raise ValueError("empty")
    times=[x[0] for x in rows];prefix=[0]
    prev=rows[0][1]-1
    for r,i,e,p in rows:
        gap=i!=prev+1;prefix.append(prefix[-1]+gap);prev=i
    stats["id_discontinuities"]=prefix[-1]
    ordered_ids=sorted(ids);stats["native_missing_ids"]=sum(max(0,b-a-1) for a,b in zip(ordered_ids,ordered_ids[1:]))
    stats["same_receipt_rows"]=sum(not unique(times,i) for i in range(len(times)))
    return start,rows,times,prefix,dict(stats)
def unique(times,i):
    return (i==0 or times[i-1]!=times[i]) and (i+1==len(times) or times[i]!=times[i+1])
def prior(rows,times,t):
    i=bisect.bisect_left(times,t)-1
    while i>=0 and times[i]>=t-AGE:
        if t-AGE<=rows[i][2]<t and unique(times,i):return i
        i-=1
def nxt(rows,times,t):
    t+=LAT;i=bisect.bisect_right(times,t)
    while i<len(rows) and times[i]<=t+AGE:
        if t<rows[i][2]<=t+AGE and unique(times,i):return i
        i+=1
def clean(prefix,a,b):
    # no discontinuity between accepted inclusive endpoints
    return a is not None and b is not None and a<=b and prefix[b+1]==prefix[a+1]
def detect(rows,times,prefix,t):
    a=bisect.bisect_left(times,t-4500*U);b=bisect.bisect_left(times,t-900*U)
    now=prior(rows,times,t);old=prior(rows,times,t-900*U)
    if a==b or now is None or old is None or not clean(prefix,a,now):return None
    accepted=[(r,e,p) for r,_,e,p in rows[a:b] if t-4500*U<=e<t-900*U]
    bins={(r-(t-4500*U))//(300*U) for r,e,p in accepted if (e-(t-4500*U))//(300*U)==(r-(t-4500*U))//(300*U)}
    if len(bins)!=12:return None
    p=rows[now][3];q=rows[old][3]
    return p>max(x[2] for x in accepted) and math.log(p/q)>=.0025
def attempt(rows,times,prefix,t):
    a=nxt(rows,times,t);b=nxt(rows,times,t+7200*U)
    if a is None:return "no_entry",ZERO
    if b is None or not clean(prefix,a,b):return "unresolved",None
    p,q=rows[a][3],rows[b][3]
    return "closed",(q/p-1,*(q*(1-.0002)*(1-f/10000)/(p*(1+.0002)*(1+f/10000))-1 for f in FEES))
def summary(rr,planned):
    states=collections.Counter(s for s,v in rr)
    known=[v for s,v in rr if v is not None];closed=[v for s,v in rr if s=="closed"]
    def mean(vals):return [st.fmean(x[i] for x in vals)*1e4 for i in range(4)] if vals else None
    return dict(states,planned=planned,known=len(known),closed=len(closed),win=sum(v[0]>0 for v in closed),known_mean_bps=mean(known),closed_mean_bps=mean(closed),all_planned_mean_bps=mean(known) if len(known)==planned else None)
def run():
    recs={r["file"]:r for r in (json.loads(l) for l in P("acquisition.jsonl").read_text().splitlines()) if r["status"]==200}
    daily={}; phases={k:{"signal":[],"baseline":[],"paired":[]} for k in ("development","evaluation")}
    for d in range(9,16):
        date=f"2026-11-{d:02}";phase="development" if d<=11 else "evaluation"
        try:start,rows,times,prefix,stats=load(date,recs)
        except (ValueError,OSError) as e:daily[date]={"error":str(e)};continue
        arms={"signal":[],"baseline":[],"paired":[]};trigger=0
        for h in range(2,21,2):
            t=start+h*3600*U
            signal=detect(rows,times,prefix,t)
            base=attempt(rows,times,prefix,t)
            selected=base if signal else ("missing_signal" if signal is None else "cash",ZERO)
            if signal and base[0]=="closed":
                lookback=bisect.bisect_left(times,t-4500*U);exit_idx=nxt(rows,times,t+7200*U)
                if not clean(prefix,lookback,exit_idx):selected=("unresolved",None)
            trigger+=signal is True
            arms["signal"].append(selected);arms["baseline"].append(base)
            a,b=selected[1],base[1]
            arms["paired"].append(("closed",tuple(x-y for x,y in zip(a,b))) if a is not None and b is not None else ("unresolved",None))
        for k in arms:phases[phase][k].extend(arms[k])
        daily[date]={"metadata":stats,"triggered":trigger,**{k:summary(v,10) for k,v in arms.items()}}
    output={"daily":daily,"aggregate":{p:{k:summary(v,30 if p=="development" else 40) for k,v in arms.items()} for p,arms in phases.items()}}
    # Small day-cluster uncertainty, no bootstrap when incomplete. Report descriptive SD and range.
    for phase,dates in (("development",range(9,12)),("evaluation",range(12,16))):
        vals=[daily[f"2026-11-{d:02}"].get("signal",{}).get("all_planned_mean_bps") for d in dates]
        vals=[v for v in vals if v is not None]
        output["aggregate"][phase]["day_cluster_descriptive"]={"complete_days":len(vals),"sample_sd_bps":[st.stdev(x[i] for x in vals) for i in range(4)] if len(vals)>1 else None}
    print(json.dumps(output,indent=2,sort_keys=True))
if __name__=="__main__":run()
