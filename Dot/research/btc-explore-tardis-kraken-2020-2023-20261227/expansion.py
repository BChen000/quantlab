"""One fixed negative 2h shock expansion; imports unchanged prior data rules."""
from base_analysis import *
def signal(d,t):
    x,y=d.prior(t-7200*U),d.prior(t)
    return math.log(y/x) if x is not None and y is not None else None
def run():
    recs=[json.loads(l) for l in Path("acquisition.jsonl").read_text().splitlines()]
    rows={r["day"]:r for r in recs if r["status"]==200}
    days=[];coverage=[];errors={}
    for y in range(2020,2024):
        for m in range(1,13):
            day=f"{y}-{m:02}-01"
            try:
                d=load(rows[day]);days.append(d)
                coverage.append({"day":day,"rows":len(d.price),"future_exchange_vs_receipt":sum(e>r for e,r in zip(d.exchange,d.receipt)),"same_receipt_rows":sum(not d.unique(i) for i in range(len(d.price)))})
            except (KeyError,ValueError,OSError) as e:
                days.append(None);errors[day]=type(e).__name__
    train=[signal(d,d.start+h*3600*U) for d in days[:24] if d for h in range(2,23)]
    valid=[x for x in train if x is not None]
    sigma=st.stdev(valid) if all(d is not None for d in days[:24]) and len(valid)>1 else None
    trials=[];triggers=0;peryear={}
    for idx,d in enumerate(days[24:]):
        ys=str(2022+idx//12);rr=peryear.setdefault(ys,[])
        for h in range(2,23):
            if d is None:row=("missing_day",None)
            elif sigma is None:row=("missing_signal",None)
            else:
                t=d.start+h*3600*U;s=signal(d,t)
                if s is None:row=("missing_signal",ZERO)
                else:
                    active=s<=-2*sigma;triggers+=int(active);row=attempt(d,t,3600*U,active)
            rr.append(row);trials.append(row)
    summary_all=summary(trials)
    if sigma is None or errors:summary_all["all_planned_mean_bps"]=None
    out={"scope":"retrospective exploratory trade-print proxy; no holdout, no executable claims",
        "coverage":coverage,"errors":errors,"days_loaded":len(coverage),"train_valid":len(valid),"train_planned":504,"sigma_log":sigma,
        "triggered":triggers,"eval":summary_all,"annual_descriptive":{y:summary(rr) for y,rr in peryear.items()}}
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":run()
