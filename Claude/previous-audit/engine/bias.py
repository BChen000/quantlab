"""How much do the matching flaws flatter results? Synthetic, for direction only."""
import subprocess,sys,json,os
HERE=os.path.dirname(os.path.abspath(__file__))
code='''
import sys,os;sys.path.insert(0,sys.argv[1]);sys.path.insert(1,os.getcwd())
os.environ["QL_TARGET"]=sys.argv[1]
from test_fixes import *;import random,json,statistics as st
from test_fixes import stream
S=dict(settle_ns=200*MS) if sys.argv[1]!="orig" else {}
# A: taker price paid on delayed feeds, same streams, same orders
paid=[];lots=0
for seed in range(1500):
    rng=random.Random(seed);E=stream(rng);end=E[-1]["r"];t=NS+(end-NS)//2;r=Replay(10**9,latency_ns=Q,response_ns=200*MS,stale_ns=2*NS,decision_band_bps=10,max_level_ppm=100_000,**S);o=None
    for i,e in enumerate(E,1):
        if o is None and e["r"]>t:r.advance(t);o=r.submit("buy",30)
        r.receive(ev(i,e["x"],e["r"],e["b"],e["a"],e["k"]))
    r.advance(end+2*NS);paid.append((o.filled,o.notional))
A=(sum(x for x,_ in paid),sum(n for _,n in paid)/sum(x for x,_ in paid))
# B: passive buy at best bid, 10 s life, price does a driftless one-tick random walk; mark at mid when it ends
pnl=[];fills=0
for seed in range(3000):
    rng=random.Random(10_000+seed);bid=9998;p=PassiveReplay(10**9,timeout_ns=10*NS,maker_fee_ppm=0,latency_ns=Q,response_ns=Q,cancel_latency_ns=Q,stale_ns=60*NS,decision_band_bps=10,max_level_ppm=100_000)
    p.receive(ev(1,NS-1,NS,((bid,50),),((bid+2,50),),"snapshot"));o=p.submit("buy",10);o.cross_allowed=False;p.advance(NS+Q);t=NS+Q;i=2
    for _ in range(40):
        t+=NS//4;u=rng.random()
        if u<.25:                                   # sweep down one tick: sells take the whole level and print one lower
            p.receive(ev(i,t-2,t-1,kind="trade",native_side="buy",trade_lots=50,trade_price_ticks=bid));i+=1
            p.receive(ev(i,t-1,t,kind="trade",native_side="buy",trade_lots=10,trade_price_ticks=bid-1));i+=1
            nb=bid-1;p.receive(ev(i,t+1,t+2,((bid,0),(nb,50)),((bid+2,0),(nb+2,50))));bid=nb;i+=1
        elif u<.5:
            nb=bid+1;p.receive(ev(i,t-1,t,((bid,0),(nb,50)),((bid+2,0),(nb+2,50))));bid=nb;i+=1
        elif u<.75:
            p.receive(ev(i,t-1,t,kind="trade",native_side="buy",trade_lots=rng.randint(5,40),trade_price_ticks=bid));i+=1;p.receive(ev(i,t+1,t+2,((bid,50),)));i+=1
    if o.filled:fills+=1;pnl.append(1e4*((bid+1)-o.notional/o.filled)/o.limit_ticks)
print(json.dumps(dict(A=A,parents_filled=fills,mean_bp=st.mean(pnl) if pnl else None,se=st.stdev(pnl)/len(pnl)**.5 if len(pnl)>1 else None)))
'''
for v in ("orig","fixes"):
    r=subprocess.run([sys.executable,"-B","-c",code,v],capture_output=True,text=True,cwd=HERE)
    print(v,r.stdout.strip() or r.stderr[-400:])
