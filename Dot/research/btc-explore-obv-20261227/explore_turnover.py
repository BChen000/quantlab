"""Stage1 explicitly post-observation exploratory turnover suppression; same sample, not confirmation."""
from explore_obv import *
def delay(seq,n=2):
    state=False; prior=None;count=0;out={}
    for i,v in seq.items():
        if v==prior:count+=1
        else:prior=v;count=1
        if count>=n:state=v
        out[i]=state
    return out
def band(bars):
    c=[b.close for b in bars];state=False;out={}
    for i in range(24,len(bars)):
        ratio=mean(c[i-6:i])/mean(c[i-24:i])-1
        if ratio>.005:state=True
        elif ratio<-.005:state=False
        out[i]=state
    return out
def selftest2():
    assert delay({24:True,25:False,26:False,27:True,28:True,29:False})=={24:False,25:False,26:False,27:False,28:True,29:True}
    b=[Bar(100+i,1,1,0,1) for i in range(144)];s=band(b);b[-1]=Bar(1,1,1,0,1);assert s==band(b)
def main2():
    selftest2();days=[]
    for date in DATES:
        p=SRC/(date+".csv.gz")
        if not p.exists():days.append({"date":date,"invalid":"missing"});continue
        try:
            bars,fill,meta=parse(p,date);t=targets(bars)
            variants={n:{i:t[i][n] for i in t} for n in ["obv","cvd","price_ma","long"]}
            variants.update({"obv_delay2":delay(variants["obv"]),"cvd_delay2":delay(variants["cvd"]),"price_ma_band50bp":band(bars)})
            res={n:{str(f):run(rule,fill,f) for f in (10,38,80)} for n,rule in variants.items()}
            days.append({"date":date,"strategies":res,"sha256":meta["sha256"]})
        except (ValueError,OSError) as e:days.append({"date":date,"invalid":str(e)})
    names=["obv","cvd","price_ma","long","obv_delay2","cvd_delay2","price_ma_band50bp"]
    pairs=[d for d in days if "strategies" in d and all(d["strategies"][n]["10"]["gradable"] for n in names)]
    summary={}
    for n in names:
        summary[n]={}
        for f in (10,38,80):
            valid=[d["strategies"][n][str(f)] for d in pairs]
            summary[n][str(f)]={"net_usd":sum(x["net_usd"] for x in valid),"gross_usd":sum(x["gross_proxy_usd"] for x in valid),"entries":sum(x["entries"] for x in valid),"missed":sum(x["missed"] for x in valid),"opps":sum(x["opportunities"] for x in valid),"turnover":sum(x["turnover_usd"] for x in valid)}
    print(json.dumps({"stage":"exploratory post-observation adaptation, no independent confirmation","all_days":days,"common_gradable_days":[d["date"] for d in pairs],"summary":summary},indent=2))
if __name__=="__main__":main2()
