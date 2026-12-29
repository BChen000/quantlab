"""Stage 1 exploratory trade-print proxy only. No network, no canonical QuantLab access."""
import csv,gzip,hashlib,json,sys,math
from datetime import datetime,timezone
from pathlib import Path
from statistics import mean
from dataclasses import dataclass
from decimal import Decimal
ROOT=Path(__file__).resolve().parent.parent
SRC=ROOT/"btc-explore-tardis-kraken-2020-2023-20261227"/"data"
DATES=[f"{year}-{m:02d}-01" for year in range(2020,2024) for m in range(1,13)]
US=1_000_000;BAR=600*US;DAY=86400*US
HEADER=["exchange","symbol","timestamp","local_timestamp","id","side","price","amount"]
@dataclass
class Bar:
    close:float=0.;vol:float=0.;signed:float=0.;unknown:float=0.;count:int=0
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for x in iter(lambda:f.read(1<<20),b""):h.update(x)
    return h.hexdigest()
def parse(p,date):
    if p.is_symlink() or not p.is_file() or p.parent.resolve()!=SRC.resolve():raise ValueError("not allowed new trade sample")
    start=int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())*US
    bars=[Bar() for _ in range(144)];fill={};seen={};prev=-1;dups=0;unknown=0;total=0
    with gzip.open(p,"rt",newline="") as f:
        rd=csv.DictReader(f)
        if rd.fieldnames!=HEADER:raise ValueError("unrecognized trade schema")
        for r in rd:
            if r["exchange"]!="kraken" or r["symbol"]!="XBT/USD":raise ValueError("unapproved instrument")
            t=int(r["local_timestamp"]);ex=int(r["timestamp"])
            if not start<=t<start+DAY or t<prev or ex>t+US:raise ValueError("invalid receipt/date/clock")
            prev=t;s=r["side"];price=float(r["price"]);q=float(r["amount"])
            if not (math.isfinite(q) and q>0 and math.isfinite(price) and price>0 and s in ("buy","sell","unknown")):raise ValueError("bad trade")
            k=r["id"]
            if k:
                payload=(ex,s,price,q)
                if k in seen:
                    if seen[k]!=payload:raise ValueError("conflicting duplicate")
                    dups+=1;continue
                seen[k]=payload
            i=(t-start)//BAR;offset=(t-start)%BAR;b=bars[i];b.close=price;b.vol+=q;b.count+=1
            if s=="unknown":b.unknown+=q;unknown+=1
            else:b.signed+=q*(1 if s=="buy" else -1)
            total+=1
            if 250000<=offset<=10*US and i not in fill:fill[i]=price
    if any(b.count==0 for b in bars):raise ValueError("missing/empty 10m bar")
    if unknown:raise ValueError("unknown aggressor side; candidate not gradable")
    return bars,fill,{"trades":total,"exact_duplicate_ids_removed":dups,"unknown_sides":unknown,"empty_bars":sum(b.count==0 for b in bars),"eligible_execution_bars":len(fill),"sha256":sha(p)}
def targets(bars):
    closes=[b.close for b in bars];ob=[0.];cv=[bars[0].signed]
    for j in range(1,len(bars)):
        b=bars[j];ob.append(ob[-1]+b.vol*(1 if b.close>=bars[j-1].close else -1));cv.append(cv[-1]+b.signed)
    def one(series,i):return mean(series[i-6:i])>mean(series[i-24:i])
    # t = boundary index i; all transforms use bars strictly before decision.
    out={}
    for i in range(24,len(bars)):
        out[i]={"obv":one(ob,i),"cvd":one(cv,i),"price_ma":one(closes,i),"long":True}
    return out
def run(target,fill,fee_bp,concession_bp=2):
    fee=fee_bp/10000;concession=concession_bp/10000
    cash=100000.;qty=0.;entry=0.;turnover=0.;gross=0.;n=miss=exposure=0;attempts=0
    for i in range(24,144):
        want=target[i] if i<143 else False
        attempts+=1
        if want and qty==0:
            if i not in fill:miss+=1
            else:
                p=fill[i];qty=1000/p;entry=p
                amount=qty*p*(1+concession)
                assert cash>=amount*(1+fee)
                cash-=amount*(1+fee);turnover+=amount;n+=1
        elif not want and qty>0:
            if i not in fill:miss+=1
            else:
                p=fill[i];amount=qty*p*(1-concession)
                cash+=amount*(1-fee);turnover+=amount;gross+=qty*(p-entry);qty=0
        if qty:exposure+=1
    if qty: return {"gradable":False,"reason":"unresolved terminal inventory","entries":n,"missed":miss,"opportunities":attempts}
    return {"gradable":True,"net_usd":cash-100000.,"gross_proxy_usd":gross,"entries":n,"missed":miss,
            "opportunities":attempts,"turnover_usd":turnover,"exposure_bars":exposure}
def selftest():
    bars=[Bar(100+i,1.,1.,0.,1) for i in range(144)]
    before=targets(bars);bars[-1]=Bar(1.,100.,-100.,0.,1)
    after=targets(bars)
    assert before==after # final uncompleted bar never enters final decision
    assert before[24]["obv"] and before[24]["cvd"] and before[24]["price_ma"]
    t={i:True for i in range(24,144)}
    result=run(t,{24:100.,143:100.},80)
    expected=1000*((1-.0002)*(1-.008)-(1+.0002)*(1+.008))
    assert math.isclose(result["net_usd"],expected,abs_tol=1e-8)
    assert not run(t,{24:100.},80)["gradable"]
    assert run(t,{},80)["entries"]==0
def main():
    selftest();days=[];missing=[]
    for date in DATES:
        p=SRC/(date+".csv.gz")
        if not p.exists():missing.append(date);continue
        try:
            bars,fill,meta=parse(p,date);ts=targets(bars)
            results={name:{str(fee):run({i:ts[i][name] for i in ts},fill,fee) for fee in (10,38,80)} for name in ("obv","cvd","price_ma","long")}
            days.append({"date":date,"meta":meta,"strategies":results})
        except (ValueError,KeyError,OSError) as exc:days.append({"date":date,"invalid":str(exc)})
    # All completed files reported; no exclusions depending on PnL.
    summary={}
    for name in ("obv","cvd","price_ma","long"):
        for fee in (10,38,80):
            valid=[d["strategies"][name][str(fee)] for d in days if "strategies" in d and d["strategies"][name][str(fee)]["gradable"]]
            summary[f"{name}_{fee}"]={"gradable_days":len(valid),"all_available_days":len(days),"requested_days":len(DATES),
              "net_usd":sum(x["net_usd"] for x in valid),"gross_proxy_usd":sum(x["gross_proxy_usd"] for x in valid),
              "entries":sum(x["entries"] for x in valid),"missed":sum(x["missed"] for x in valid),
              "opportunities":sum(x["opportunities"] for x in valid),"turnover_usd":sum(x["turnover_usd"] for x in valid)}
    print(json.dumps({"scope":"STAGE 1 exploratory real trades, trade-print proxy not execution proof, sparse first-of-month days", "missing":missing,"days":days,"summary":summary},indent=2))

def ma_transfer():
    selftest();days=[]
    for date in DATES:
        p=SRC/(date+".csv.gz")
        try:
            bars,fill,meta=parse(p,date);t=targets(bars)
            ma={i:t[i]["price_ma"] for i in t};long={i:True for i in t};banded={}
            state=False;c=[b.close for b in bars]
            for i in range(24,len(bars)):
                r=mean(c[i-6:i])/mean(c[i-24:i])-1
                if r>.005:state=True
                elif r<-.005:state=False
                banded[i]=state
            res={n:{str(f):run(v,fill,f) for f in (10,38,80)} for n,v in {"ma":ma,"band":banded,"long":long}.items()}
            days.append({"date":date,"meta":meta,"strategies":res})
        except (OSError,ValueError) as exc:days.append({"date":date,"invalid":str(exc)})
    common=[d for d in days if "strategies" in d and all(d["strategies"][n]["10"]["gradable"] for n in ("ma","band","long"))]
    summary={}
    for n in ["ma","band","long"]:
        summary[n]={}
        for f in (10,38,80):
            valid=[d["strategies"][n][str(f)] for d in common]
            summary[n][str(f)]={"net_usd":sum(x["net_usd"] for x in valid),"gross_usd":sum(x["gross_proxy_usd"] for x in valid),"entries":sum(x["entries"] for x in valid),"missed":sum(x["missed"] for x in valid),"positive_days":sum(x["net_usd"]>0 for x in valid)}
    print(json.dumps({"scope":"exploratory post-2024 transfer 2020-2023 sparse trade-proxy; no confirmation","days":days,"common_gradable":[d["date"] for d in common],"summary":summary},indent=2))
if __name__=="__main__":ma_transfer()
