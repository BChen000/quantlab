"""Stage1 execution sensitivity on the same historical sample, no canonical/market access."""
from explore_obv import *
from explore_turnover import delay,band
QUOTES=ROOT/"btc-explore-aflow-20261227"/"quotes"
QHEADER=["exchange","symbol","timestamp","local_timestamp","ask_amount","ask_price","bid_price","bid_amount"]
def quote_arrivals(p,date):
    if p.is_symlink() or not p.is_file() or p.parent.resolve()!=QUOTES.resolve():raise ValueError("wrong quote path")
    start=int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())*US
    arrivals=[(i,start+i*BAR+250000) for i in range(24,144)]
    idx=0;latest=None;out={};prev=-1;rows=invalid=0
    def record(i,t):
        if latest is None:return
        local,ex,ask,bid,aq,bq=latest
        if 0<=t-local<=US and -100000<=t-ex<=US:out[i]=(ask,bid,aq,bq)
    with gzip.open(p,"rt",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=QHEADER:raise ValueError("quote schema mismatch")
        for r in reader:
            if r["exchange"]!="kraken" or r["symbol"]!="XBT/USD":raise ValueError("quote instrument mismatch")
            local=int(r["local_timestamp"]);ex=int(r["timestamp"])
            if local<prev or not start<=local<start+DAY:raise ValueError("quote receipt out of sequence/date")
            prev=local;rows+=1
            # A quote whose receipt is exactly t+250ms is known at decision arrival; all same-time rows included.
            while idx<len(arrivals) and arrivals[idx][1]<local:record(*arrivals[idx]);idx+=1
            try:
                a=float(r["ask_price"]);b=float(r["bid_price"]);aq=float(r["ask_amount"]);bq=float(r["bid_amount"])
                if not (0<b<a and aq>0 and bq>0 and all(map(math.isfinite,(a,b,aq,bq)))):raise ValueError
                latest=(local,ex,a,b,aq,bq)
            except (TypeError,ValueError):
                latest=None;invalid+=1
    while idx<len(arrivals):record(*arrivals[idx]);idx+=1
    return out,{"rows":rows,"invalid_rows":invalid,"fresh_arrivals":len(out),"sha256":sha(p)}
def qrun(target,quotes,fee_bp,extra_bp):
    f=fee_bp/10000;c=extra_bp/10000;cash=100000.;qty=0.;entry=0.;turnover=0.;gross=0.;n=miss=0;attempts=0
    for i in range(24,144):
        want=target[i] if i<143 else False;attempts+=1
        if want and qty==0:
            if i not in quotes:miss+=1;continue
            a,b,aq,bq=quotes[i];q=1000/a
            if q>.1*aq:miss+=1;continue
            qty=q;entry=(a+b)/2
            amount=qty*a*(1+c);cash-=amount*(1+f);turnover+=amount;n+=1
        elif not want and qty>0:
            if i not in quotes:miss+=1;continue
            a,b,aq,bq=quotes[i]
            if qty>.1*bq:miss+=1;continue
            amount=qty*b*(1-c);cash+=amount*(1-f);turnover+=amount;gross+=qty*((a+b)/2-entry);qty=0
    out={"gradable":qty==0,"entries":n,"missed":miss,"opportunities":attempts}
    if qty:out["reason"]="unresolved terminal inventory"
    else:out.update(net_usd=cash-100000.,gross_mid_usd=gross,turnover_usd=turnover)
    return out
def qtest():
    target={i:True for i in range(24,144)}
    q={24:(101.,99.,10.,10.),143:(101.,99.,10.,10.)}
    # $1000/101 = ~9.9 lots > 10% visible => explicit no-fill.
    assert qrun(target,q,0,0)["entries"]==0
    q={24:(101.,99.,1000.,1000.),143:(101.,99.,1000.,1000.)}
    x=qrun(target,q,0,0)
    assert x["entries"]==1 and math.isclose(x["net_usd"],1000*(99/101-1),abs_tol=1e-8)
    assert qrun(target,{24:q[24]},0,0)["gradable"] is False
def mainq():
    qtest();days=[]
    for date in DATES:
        p=SRC/(date+".csv.gz");qp=QUOTES/(date+".csv.gz")
        try:
            bars,_,meta=parse(p,date);quotes,qmeta=quote_arrivals(qp,date);t=targets(bars)
            variants={n:{i:t[i][n] for i in t} for n in ["obv","cvd","price_ma","long"]}
            variants.update(obv_delay2=delay(variants["obv"]),cvd_delay2=delay(variants["cvd"]),price_ma_band50bp=band(bars))
            results={n:{str(f)+"/"+str(c):qrun(v,quotes,f,c) for f in (10,38,80) for c in (0,2)} for n,v in variants.items()}
            days.append({"date":date,"source":meta,"quotes":qmeta,"strategies":results})
        except (OSError,ValueError) as e:days.append({"date":date,"invalid":str(e)})
    names=["obv","cvd","price_ma","long","obv_delay2","cvd_delay2","price_ma_band50bp"]
    common=[d for d in days if "strategies" in d and all(d["strategies"][n]["10/0"]["gradable"] for n in names)]
    summary={}
    for n in names:
        summary[n]={}
        for f in (10,38,80):
            for c in (0,2):
                k=str(f)+"/"+str(c)
                valid=[d["strategies"][n][k] for d in common]
                summary[n][k]={"net_usd":sum(x["net_usd"] for x in valid),"entries":sum(x["entries"] for x in valid),"missed":sum(x["missed"] for x in valid),"opps":sum(x["opportunities"] for x in valid)}
    print(json.dumps({"scope":"exploratory quote sensitivity on same 2024 sample; not verified fills","days":days,"all_dates":DATES,"common_gradable":[d["date"] for d in common],"summary":summary},indent=2))
if __name__=="__main__":mainq()
