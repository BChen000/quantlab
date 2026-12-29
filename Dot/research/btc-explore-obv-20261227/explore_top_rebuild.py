"""Original Stage1 conservative displayed-bid rebuild proxy, not matched native L3."""
from explore_quote import *
from random import Random
FIVE=300*US
def quote_features(p,date):
    start=int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())*US
    # decision grid begins at 00:05 and finishes 23:50, with exit by 23:55
    grid=[start+i*FIVE for i in range(1,287)];idx=0;last=None;anchor=None;rise=0;valid=False;features={};arrivals={}
    # Stream each quote and use only receipts before decision timestamp. Capture snapshots at arrival separately.
    milestones=[]
    for t in grid:milestones.extend([(t-60*US,0,t),(t,1,t),(t+250000,2,t),(t+FIVE+250000,3,t)])
    milestones.sort();j=0
    def fresh(q,t,strict=True):
        return q is not None and 0<=t-q[0]<=US and -100000<=t-q[1]<=US and (not strict or q[0]<t)
    def process(t,kind,decision):
        nonlocal anchor,rise,valid
        if kind==0:
            anchor=last if fresh(last,t) else None;rise=0;valid=anchor is not None
        elif kind==1:
            if valid and anchor and fresh(last,t) and last[3]==anchor[3]:
                features[decision]={"r":10000*((last[2]+last[3])/(anchor[2]+anchor[3])-1),"R":rise/anchor[5]}
            anchor=None;valid=False
        else:
            if fresh(last,t,False):arrivals[(decision,kind)]=last
    with gzip.open(p,"rt",newline="") as f:
        rd=csv.DictReader(f)
        if rd.fieldnames!=QHEADER:raise ValueError("unknown quote schema")
        prev=-1
        for row in rd:
            local=int(row["local_timestamp"]);ex=int(row["timestamp"])
            if row["exchange"]!="kraken" or row["symbol"]!="XBT/USD" or not start<=local<start+DAY or local<prev:raise ValueError("quote scope/clock")
            prev=local
            # Feature start/time strict-before; arrivals use prior quote conservatively too at ties.
            while j<len(milestones) and milestones[j][0]<=local:process(*milestones[j]);j+=1
            try:
                a,b,aq,bq=map(float,(row["ask_price"],row["bid_price"],row["ask_amount"],row["bid_amount"]))
                if not(0<b<a and aq>0 and bq>0 and all(map(math.isfinite,(a,b,aq,bq)))):raise ValueError
                now=(local,ex,a,b,aq,bq)
            except ValueError:now=None
            if valid:
                if now is None or last is None or now[3]!=anchor[3] or last[3]!=anchor[3]:valid=False
                else:rise+=max(0,now[5]-last[5])
            last=now
    while j<len(milestones):process(*milestones[j]);j+=1
    return grid,features,arrivals
def flow_windows(p,date,grid):
    start=int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())*US
    values={t:[0.,0.,True,set()] for t in grid}
    with gzip.open(p,"rt",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=HEADER:raise ValueError("trade schema")
        prev=-1
        for row in reader:
            t=int(row["local_timestamp"]);ex=int(row["timestamp"])
            if row["exchange"]!="kraken" or row["symbol"]!="XBT/USD" or not start<=t<start+DAY or t<prev:raise ValueError("trade scope/clock")
            prev=t;decision=start+((t-start)//FIVE+1)*FIVE
            if decision not in values or decision-t>60*US:continue
            item=values[decision];price=float(row["price"]);q=float(row["amount"]);s=row["side"]
            ident=(t,ex,price,q,s) if not row["id"] else row["id"]
            if ident in item[3] or ex>t+100000 or s not in ("buy","sell") or q<=0 or not math.isfinite(q):item[2]=False;continue
            item[3].add(ident);item[0]+=q*(1 if s=="buy" else -1);item[1]+=q
    return {k:v[0]/v[1] for k,v in values.items() if v[2] and v[1]>0}
def sim_day(grid,feat,flow,arrivals,seed):
    rand=Random(seed)
    stats={n:{ "opportunities":len(grid),"signals":0,"closed":0,"missing_entry":0,"unresolved":0,"net_known":{str(f)+"/"+str(c):0. for f in (10,38,80) for c in (0,2)}} for n in ("stall","rebuild","random_half")}
    eligible=0
    for t in grid:
        placebo=rand.random()<.5
        if t not in feat or t not in flow:continue
        eligible+=1
        stall=flow[t]<=-.5 and feat[t]["r"]>=-5
        flags={"stall":stall,"rebuild":stall and feat[t]["R"]>=.5,"random_half":stall and placebo}
        for n,flag in flags.items():
            if not flag:continue
            a=stats[n];a["signals"]+=1
            if a["unresolved"]>0:continue # no stacking inventory
            if (t,2) not in arrivals:a["missing_entry"]+=1;continue
            e=arrivals[t,2];q=1000/e[2]
            if q>.1*e[4]:a["missing_entry"]+=1;continue
            if (t,3) not in arrivals or q>.1*arrivals[t,3][5]:
                a["unresolved"]+=1;continue
            x=arrivals[t,3];a["closed"]+=1
            for f in (10,38,80):
                for c in (0,2):
                    a["net_known"][str(f)+"/"+str(c)]+=q*(x[3]*(1-f/10000)*(1-c/10000)-e[2]*(1+f/10000)*(1+c/10000))
    return eligible,stats
def mainr():
    result=[]
    for j,date in enumerate(DATES):
        grid,feat,arrivals=quote_features(QUOTES/(date+".csv.gz"),date)
        flow=flow_windows(SRC/(date+".csv.gz"),date,grid)
        n,stats=sim_day(grid,feat,flow,arrivals,26122027+j)
        result.append({"date":date,"planned":len(grid),"quote_features":len(feat),"trade_features":len(flow),"joint_features":n,"stats":stats})
    # report eval only, training diagnostics separate; no parameter changes.
    ev=result[6:];summary={}
    for n in ("stall","rebuild","random_half"):
        a=[d["stats"][n] for d in ev]
        summary[n]={k:sum(x[k] for x in a) for k in ("opportunities","signals","closed","missing_entry","unresolved")}
        summary[n]["known_closed_net_sum_not_grade"]={k:sum(x["net_known"][k] for x in a) for k in a[0]["net_known"]}
    print(json.dumps({"scope":"Stage1 proxy; all data previously viewed for other tests, no confirmation","training_diagnostics":result[:6],"evaluation_days":ev,"joint_evaluation_features":sum(x["joint_features"] for x in ev),"evaluation_summary":summary},indent=2))
if __name__=="__main__":mainr()
