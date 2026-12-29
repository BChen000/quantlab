import csv, gzip, datetime as dt, statistics as st, math, pathlib, json
ROOT=pathlib.Path(__file__).resolve().parent.parent
UTC=dt.timezone.utc
def load_marks(path,day,symbol):
    base=int(dt.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())*1000000
    targets=[base+(15*3600+i*300)*1000000+j for i in range(25) for j in (0,250000)]
    out={}; n=0; last=None; last_receipt=-1; ambiguous=False
    with gzip.open(path,'rt',newline='') as f:
        for r in csv.DictReader(f):
            receipt=int(r['local_timestamp'])
            if receipt<last_receipt: raise ValueError("unordered receipt")
            while n<len(targets) and targets[n]<=receipt:
                t=targets[n]; out[t-base]=None
                if last and not ambiguous:
                    ex,rec,ask,aq,bid,bq=last
                    if t-rec<=1000000 and -100000<=t-ex<=1000000:
                        out[t-base]=(ask,aq,bid,bq)
                n+=1
            if n==len(targets): break
            assert r['symbol']==symbol, r['symbol']
            ask,aq,bid,bq=map(float,(r['ask_price'],r['ask_amount'],r['bid_price'],r['bid_amount']))
            vals=(int(r['timestamp']),receipt,ask,aq,bid,bq)
            valid=all(map(math.isfinite,vals)) and 0<bid<=ask and aq>0 and bq>0
            if receipt==last_receipt:
                ambiguous=ambiguous or vals!=last
            else: ambiguous=False
            last=vals if valid else None
            last_receipt=receipt
    while n<len(targets): out[targets[n]-base]=None; n+=1
    return out
def spread(q):
    return (q[0]-q[2])*20000/(q[0]+q[2])
def evaluate(m,side):
    k=lambda i,a=0: (15*3600+i*300)*1000000+a
    midq=m[k(12)]
    if midq is None: return {"status":"missing_decision"}
    mid=(midq[0]+midq[2])/2; qty=100/mid
    def quote(i,a=250000):
        q=m[k(i,a)]
        if q is None: return None
        price,size=q[:2] if side=="buy" else q[2:]
        return price if size>=10*qty else None
    immediate=quote(12); timing=None; chosen=None; fallback=False
    for i in range(12,25):
        earlier=[spread(m[k(j)]) for j in range(i-12,i) if m[k(j)] is not None]
        current=m[k(i)]
        if i==12 and len(earlier)<10:
            fallback=True; timing=immediate; chosen=12 if timing is not None else None; break
        eligible=i==24 or (len(earlier)>=10 and current is not None and quote(i,0) is not None and spread(current)<=st.median(earlier))
        if eligible:
            timing=quote(i)
            if timing is not None: chosen=i; break
    endq=m[k(24)]
    opportunity=None if endq is None else ((endq[0]+endq[2])/2-mid)/mid*10000*(1 if side=="buy" else -1)
    return dict(status="gradable",mid=mid,immediate=immediate,timing=timing,delay_min=None if chosen is None else 5*(chosen-12),fallback=fallback,opportunity_bps=opportunity)
def is_bps(r,which,side,fee,extra):
    p=r[which]
    if p is None:return None
    d=1 if side=="buy" else -1
    return d*(p*(1+d*extra/10000)*(1+d*fee/10000)-r["mid"])/r["mid"]*10000
def run():
    venues=[("Kraken",ROOT/"btc-explore-aflow-20261227/quotes","XBT/USD",[10,38,80]),("Binance.US",ROOT/"btc-explore-tardis-binanceus-btcusd-2026-20261227/data","BTCUSD",[2.5,5,10])]
    result={}
    for name,d,symbol,fees in venues:
        files=sorted(d.glob("*.csv.gz" if name=="Kraken" else "*-quotes.csv.gz"))
        rows=[]
        for f in files:
            day=f.name[:10]
            m=load_marks(f,day,symbol)
            for side in ["buy","sell"]:rows.append(dict(day=day,side=side,**evaluate(m,side)))
        summary={}
        for side in ["buy","sell","both"]:
            a=[r for r in rows if side=="both" or r["side"]==side]
            g=[r for r in a if r["status"]=="gradable"]
            paired=[r for r in g if r["immediate"] is not None and r["timing"] is not None]
            s=dict(scheduled=len(a),gradable=len(g),immediate_filled=sum(r["immediate"] is not None for r in g),timing_filled=sum(r["timing"] is not None for r in g),paired=len(paired),fallback=sum(r["fallback"] for r in g),paired_delay_min=st.mean(r["delay_min"] for r in paired) if paired else None,
                   no_timing_fill_with_deadline_mark=sum(r["timing"] is None and r["opportunity_bps"] is not None for r in g),costs={})
            for fee in fees:
                for extra in [0,2]:
                    vals=[(is_bps(r,"immediate",r["side"],fee,extra),is_bps(r,"timing",r["side"],fee,extra)) for r in paired]
                    s["costs"][f"{fee}+{extra}"]=dict(immediate=st.mean(i for i,t in vals),timing=st.mean(t for i,t in vals),delta=st.mean(t-i for i,t in vals)) if vals else None
            summary[side]=s
        result[name]={"summary":summary,"intents":rows}
    return result
if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
