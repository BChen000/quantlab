"""Independent synthetic-only SPY protocol check; no data readers or provider APIs."""
from __future__ import annotations
import calendar
import datetime as dt
import json
import math
import statistics
from pathlib import Path
import numpy as np
# Import the production implementation only for the final comparison.
from quantlab.spy_risk_protocol import Tape, Dividend, score_synthetic

COST=.0005
INIT=100000.
FIRST=72
N=120
REPS=10000
SEED=26122026

# Two deliberately artificial sessions per month, not a real-exchange calendar.
days=[]
for k in range(FIRST+N+1):
    year,month=2000+k//12,k%12+1
    days.extend([dt.date(year,month,1),dt.date(year,month,25)])
days.append(dt.date(2000+(FIRST+N+1)//12,(FIRST+N+1)%12+1,1))
dates=np.array(days,dtype="datetime64[D]")
t=dates.astype("datetime64[ns]")
opens_at=t+np.timedelta64(14,"h")+np.timedelta64(30,"m")
closes_at=t+np.timedelta64(21,"h")
oa=opens_at+np.timedelta64(1,"m")
ca=closes_at+np.timedelta64(1,"m")
cut=opens_at-np.timedelta64(5,"m")
splits=[1.]*len(days)
splits[80]=2.
splits[282]=2.
basis=100.
opening=[];closing=[]
for i in range(len(days)):
    basis/=splits[i]
    basis*=math.exp(.004+.035*math.sin(i/19)+.012*math.cos(i/5))
    opening.append(basis)
    closing.append(basis*(1+.006*math.sin(i/3)))
div_specs=[(122,2.15,125),(168,1.20,170),(283,.70,288),(370,.40,375)]
divs=tuple(Dividend(f"fixture-{i}",dates[i],a,opens_at[i]-np.timedelta64(2,"D"),
                    opens_at[p]+np.timedelta64(1,"h")) for i,a,p in div_specs)
tape=Tape(dates,dates.copy(),np.array(opening),np.array(closing),np.array(splits),
          opens_at,closes_at,oa,ca,opens_at-np.timedelta64(1,"D"),cut,divs)
ends=list(range(1,len(days)-1,2))
recorded=np.array([closes_at[i]+np.timedelta64(10,"m") for i in ends])

# Independent self-financing account: solve the allocation fixed point by
# monotone bisection, not the production closed form.
def reference_path(start,stop,alloc,rate):
    cash,q=INIT,0.
    pending={}
    marks=[]; pre=[]; post=[]; exp=[]; fees=[]
    for i in range(start,stop+1):
        q*=splits[i]
        for ex,amt,pay in div_specs:
            if i==ex:pending[ex]=q*amt
            if i==pay+1:cash+=pending.pop(ex,0.)
        rec=sum(pending.values())
        current=q*opening[i]
        wealth=cash+current
        pre.append(wealth+rec);marks.append(wealth+rec)
        target=0. if i==stop else alloc.get(i)
        fee=0.
        if target is not None:
            lo,hi=0.,wealth
            for _ in range(100):
                mid=(lo+hi)/2
                if mid-target*(wealth-rate*abs(mid-current))>0:hi=mid
                else:lo=mid
            val=(lo+hi)/2
            fee=rate*abs(val-current)
            cash=wealth-val-fee
            q=val/opening[i]
        nav=cash+q*opening[i]+rec
        post.append(nav);marks.append(nav);fees.append(fee);exp.append(q*opening[i]/nav)
    return dict(start=start,stop=stop,pre=pre,post=post,marks=marks,fees=fees,exposure=exp)

signals={}
for k in range(11,len(ends)-1):
    i=ends[k]
    adjusted=[closing[j]/math.prod(splits[j+1:i+1]) for j in ends[k-11:k+1]]
    signals[k]=float(closing[i]>statistics.mean(adjusted))
month_opens=[i+1 for i in ends]
shadow_start=month_opens[11]; shadow_end=month_opens[-1]
reference_shadow=reference_path(shadow_start,shadow_end,
  {month_opens[i]:signals[i] for i in range(11,len(ends)-1)},0.)
reference_hold=reference_path(shadow_start,shadow_end,
  {month_opens[i]:1. for i in range(11,len(ends)-1)},0.)
pairs=[]
for i in range(11,len(ends)-1):
    j,k=month_opens[i]-shadow_start,month_opens[i+1]-shadow_start
    pairs.append((oa[month_opens[i+1]],reference_shadow["pre"][k]/reference_shadow["pre"][j]-1,
                  reference_hold["pre"][k]/reference_hold["pre"][j]-1))
weights=[]
for i in range(FIRST,FIRST+N):
    known=[x for x in pairs if x[0]<=recorded[i]][-60:]
    assert len(known)==60
    a,b=zip(*[(x[1],x[2]) for x in known])
    weights.append(min(1.,statistics.stdev(a)/statistics.stdev(b)))

selected=month_opens[FIRST:FIRST+N+1]
start,stop=selected[0],selected[-1]
paths={
"timing":reference_path(start,stop,dict(zip(selected[:-1],[signals[i] for i in range(FIRST,FIRST+N)])),COST),
"matched":reference_path(start,stop,dict(zip(selected[:-1],weights)),COST),
"spy":reference_path(start,stop,dict(zip(selected[:-1],[1.]*N)),COST),
"fixed70":reference_path(start,stop,dict(zip(selected[:-1],[.7]*N)),COST),
}
duration=(days[stop]-days[start]).days
def drawdown(values):
    peak=values[0];loss=0.
    for value in values:
        peak=max(peak,value);loss=max(loss,1-value/peak)
    return loss
def ref_stats(p):
    daily=[p["post"][i]/(INIT if i==1 else p["post"][i-1])-1 for i in range(1,len(p["post"]))]
    return {"drawdown":drawdown(p["marks"]),
            "cagr":(p["post"][-1]/INIT)**(365.2425/duration)-1,
            "annualized_daily_volatility":statistics.stdev(daily)*math.sqrt(252),
            "costs_dollars":sum(p["fees"]),
            "average_post_open_exposure":statistics.mean(p["exposure"][:-1])}
def chunks(p):
    monthly=[]
    for lo,hi in zip(selected[:-1],selected[1:]):
        vals=[]
        for j in range(lo-start+1,hi-start+1):
            vals.append(p["pre"][j]/p["post"][j-1])
            vals.append(1. if j==stop-start else p["post"][j]/p["pre"][j])
        monthly.append(vals)
    return monthly
def quantile(a):
    a.sort(); k=(len(a)-1)*.025; i=int(k); f=k-i
    return a[i]*(1-f)+a[min(i+1,len(a)-1)]*f
def bootstrap_ref(block):
    a,b=paths["timing"],paths["matched"]
    ca,cb=chunks(a),chunks(b)
    rng=np.random.Generator(np.random.PCG64(SEED))
    draws=rng.integers(0,N,size=(REPS,N//block))
    benefits=[];growths=[]
    for row in draws:
        wa,wb=a["post"][0]/INIT,b["post"][0]/INIT
        peak_a,peak_b=max(1.,wa),max(1.,wb)
        dda,ddb=1-wa/peak_a,1-wb/peak_b
        for begin in row:
            for m in range(block):
                j=(int(begin)+m)%N
                for u,w in zip(ca[j],cb[j]):
                    wa*=u;wb*=w
                    peak_a=max(peak_a,wa);peak_b=max(peak_b,wb)
                    dda=max(dda,1-wa/peak_a);ddb=max(ddb,1-wb/peak_b)
        wa*=a["post"][-1]/a["pre"][-1];wb*=b["post"][-1]/b["pre"][-1]
        dda=max(dda,1-wa/max(peak_a,wa));ddb=max(ddb,1-wb/max(peak_b,wb))
        benefits.append(ddb-dda);growths.append(wa**(365.2425/duration)-wb**(365.2425/duration))
    return {"benefit_lower":quantile(benefits),"growth_lower":quantile(growths)}
actual=score_synthetic(tape,recorded,dates[ends[FIRST]])
assert len(actual["matched_weights"])==N
error_w=max(abs(a-b) for a,b in zip(weights,actual["matched_weights"]))
assert error_w<1e-10
metrics={}
for name,p in paths.items():
    reference=ref_stats(p)
    diffs={k:abs(v-actual["performance"][name][k]) for k,v in reference.items()}
    assert all(d<1e-8 if k!="costs_dollars" else d<1e-5 for k,d in diffs.items()),(name,diffs)
    metrics[name]=diffs
boot={}
for block in (6,12,24):
    reference=bootstrap_ref(block)
    diffs={k:abs(v-actual["uncertainty"][str(block)][k]) for k,v in reference.items()}
    assert max(diffs.values())<1e-8,(block,diffs)
    boot[str(block)]=diffs
evidence={"fixture":"artificial two-session months, deterministic sin/cos prices; not NYSE history",
          "monthly_score_intervals":N,"independent_shadow_weight_max_abs_error":error_w,
          "performance_abs_differences":metrics,"bootstrap_absolute_differences":boot,
          "bootstrap_configurations":[6,12,24],"resamples_each":REPS,
          "tolerances":{"weight_absolute":1e-10,"performance_and_ci_absolute":1e-8,"costs_dollars_absolute":1e-5},
          "market_data_read":False,"activation":False}
Path(__file__).with_name("SPY-independent-synthetic-verification.json").write_text(json.dumps(evidence,indent=2)+"\n")
print("Independent path and paired bootstrap checks passed on 120 artificial months and 30,000 draws.")
