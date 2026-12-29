"""Regression tests. Default: proposed fixes. With QL_TARGET=orig: the saved originals (failures expected).
Offline, synthetic events only."""
import os,sys,unittest,random,math
HERE=os.path.dirname(os.path.abspath(__file__));TARGET=os.environ.get("QL_TARGET","fixes")
sys.path.insert(0,os.path.join(HERE,TARGET))
if TARGET=="orig":sys.path.append(os.path.join(HERE,"fixes"))      # gate.py and quotes.py are new files
import numpy as np
from replay import Replay,Event,Instrument,NS
from passive import PassiveReplay
import aflow
Q=NS//4;MS=NS//1000;NEW=TARGET!="orig"
def ev(i,x,r,bids=(),asks=(),kind="delta",**k):return Event(str(i),i,i-1,x,r,r,0,kind,bids,asks,**k).pinned()
def world(cls=Replay,**k):
    o=dict(latency_ns=Q,response_ns=Q,stale_ns=NS,decision_band_bps=10,max_level_ppm=100_000);o.update(k)
    e=cls(100_000_000,**o);assert e.receive(ev(1,NS-1,NS,((9998,1000),),((10000,1000),),"snapshot"));return e
S=dict(settle_ns=200*MS) if NEW else {}

def reference(events,orders,latency,stale,cap_ppm,band):
    """Independent matcher. Decide on what had been RECEIVED, match on what the VENUE had.
    used[p] = what we already took at a level, never more than the level has shown since."""
    cash=0;out=[];ask={};used={};last=None;i=0;cap=lambda p:ask[p]*cap_ppm//1_000_000
    for t,qty in orders:
        ask0=min(_state([e for e in events if e["r"]<=t])[1]);T=t+latency
        while i<len(events) and events[i]["x"]<=T:
            for p,q in events[i]["a"]:
                if q:ask[p]=q;used[p]=min(used.get(p,0),cap(p))
                else:ask.pop(p,None);used.pop(p,None)
            last=events[i]["x"];i+=1
        got=[];left=qty
        for p in sorted(ask) if T-last<=stale else ():
            if p*10_000>ask0*(10_000+band):break
            z=min(left,cap(p)-used.get(p,0))
            if z>0:got.append((p,z));left-=z;used[p]=used.get(p,0)+z;n=p*z;cash-=n+-(-n*1000//1_000_000)
        out.append(got)
    return cash,out
def _state(ev_):
    b,a,last,d={},{},None,{}
    for e in ev_:
        for side,rows in ((b,e["b"]),(a,e["a"])):
            for p,q in rows:
                if q:side[p]=q
                else:
                    side.pop(p,None)
                    if side is a:d[p]=d.get(p,0)+1
        last=e["x"]
    return b,a,last,d
def stream(rng,n=60):
    """Change-only ask ladder that drifts, with a random feed delay per message."""
    asks={10000:1000,10002:1000,10004:1000,10006:1000};ev_=[dict(x=NS-1,r=NS,b=((9990,1000),),a=tuple(asks.items()),k="snapshot")];x=NS;r=NS
    for _ in range(n):
        x+=rng.randint(5,120)*MS;r=max(r+1,x+rng.randint(1,150)*MS);p=rng.choice(list(asks));mode=rng.random()
        if mode<.35 and len(asks)>2:asks.pop(p);a=((p,0),)
        elif mode<.6:p=rng.randrange(9992,10012,2);asks[p]=rng.randint(100,2000);a=((p,asks[p]),)
        else:asks[p]=rng.randint(100,2000);a=((p,asks[p]),)
        ev_.append(dict(x=x,r=r,b=(),a=a,k="delta"))
    return ev_

class ReplayFixes(unittest.TestCase):
    def test_vanished_ask_known_late(self):
        """Ask leaves the venue 100 ms before we arrive; we hear 20 ms after. Must not fill at the old price."""
        e=world(**S);o=e.submit("buy",10);e.receive(ev(2,NS+Q-100*MS,NS+Q+20*MS,(),((10000,0),(10020,1000))));e.advance(NS+2*Q)
        self.assertTrue(o.filled==0 or not e.terminal()["integrity_ok"])
    def test_late_event_is_flagged_without_settlement(self):
        e=world();o=e.submit("buy",10);e.receive(ev(2,NS+Q-100*MS,NS+Q+20*MS,(),((10000,0),(10020,1000))))
        self.assertFalse(e.terminal()["integrity_ok"])
    def test_tie_both_call_orders(self):
        for first in (False,True):
            with self.subTest(advance_first=first):
                e=world(**S);o=e.submit("buy",10);t=NS+Q
                if first:e.advance(t)
                e.receive(ev(2,t-1,t,(),((10000,0),(10020,1000))));e.advance(t+NS)
                self.assertTrue(o.filled==0 or not e.terminal()["integrity_ok"])
    def test_two_messages_in_one_packet(self):
        e=world();self.assertTrue(e.receive(ev(2,NS+5,NS+10,(),((10000,900),))));self.assertTrue(e.receive(ev(3,NS+5,NS+10,(),((10000,800),))));self.assertTrue(e.terminal()["integrity_ok"])
    def test_unchanged_quote_with_live_feed(self):
        e=world();e.receive(ev(2,NS+900*MS,NS+901*MS,kind="heartbeat"));e.advance(NS+1500*MS);o=e.submit("buy",10);e.receive(ev(3,NS+1700*MS,NS+1701*MS,kind="heartbeat"));e.advance(NS+3*NS)
        self.assertEqual(o.filled,10)
    def test_dead_feed_still_blocks(self):
        e=world();e.advance(3*NS);self.assertEqual(e.submit("buy",10).status,"rejected")
    def test_no_stacked_inventory(self):
        e=world(stale_ns=10*NS,**(dict(single_position=True) if NEW else {}));e.submit("buy",10);e.advance(2*NS);e.submit("sell",10);n=e.submit("buy",10)
        e.receive(ev(2,2*NS+5,2*NS+10,((9998,0),(9980,1000)),()));e.advance(3*NS);self.assertEqual((n.filled,e.held),(0,10))
    def test_integer_units(self):
        for v in (1.0,True):
            with self.subTest(v=v),self.assertRaises((ValueError,TypeError)):Replay(10**8,instrument=Instrument(tick_lot_atoms=v))
    def test_against_independent_matcher(self):
        """300 random delayed feeds: fills, prices and cash must equal the separate reference."""
        bad=0
        for seed in range(300):
            rng=random.Random(seed);E=stream(rng);end=E[-1]["r"];orders=[(NS+int((k+1)*(end-NS)/4),rng.randint(1,150)) for k in range(3)]
            r=Replay(10**9,latency_ns=Q,response_ns=200*MS,stale_ns=2*NS,decision_band_bps=10,max_level_ppm=100_000,**S);subs=[];todo=list(orders)
            for i,e in enumerate(E,1):
                while todo and todo[0][0]<e["r"]:
                    t,q=todo.pop(0);r.advance(t);subs.append(r.submit("buy",q))
                r.receive(ev(i,e["x"],e["r"],e["b"],e["a"],e["k"]))
            while todo:t,q=todo.pop(0);r.advance(t);subs.append(r.submit("buy",q))
            r.advance(end+2*NS)
            self.assertFalse([o.reason for o in subs if o.status=="rejected"]);keep=range(len(subs))
            cash,ref=reference(E,[orders[k] for k in keep],Q,2*NS,100_000,10);got=[[(f["price_ticks"],f["lots"]) for f in subs[k].fills] for k in keep]
            bad+=(got!=ref or r.cash-10**9!=cash)
        self.assertEqual(bad,0,f"{bad} of 300 feeds matched differently")
    def test_future_events_never_change_the_past(self):
        for cut in (15,25):
            a=stream(random.Random(3));b=a[:cut]+[dict(e,a=tuple((p,q and 777) for p,q in e["a"])) for e in a[cut:]];logs=[]
            for E in (a,b):
                r=Replay(10**9,latency_ns=Q,response_ns=200*MS,stale_ns=2*NS,**S);o=None
                for i,e in enumerate(E,1):
                    if i==10:o=r.submit("buy",20)
                    r.receive(ev(i,e["x"],e["r"],e["b"],e["a"],e["k"]))
                    if i==cut:logs.append(([dict(x) for x in r.audit],r.cash,r.held))
            self.assertEqual(*logs)
class PassiveFixes(unittest.TestCase):
    def rest(self):
        p=world(PassiveReplay,timeout_ns=10*NS,maker_fee_ppm=0,cancel_latency_ns=Q,stale_ns=60*NS);o=p.submit("buy",10);p.advance(NS+Q);self.assertEqual(o.status,"resting");return p,o
    def test_trade_through_fills_us(self):
        p,o=self.rest();p.receive(ev(2,2*NS-1,2*NS,kind="trade",native_side="buy",trade_lots=50,trade_price_ticks=9997));self.assertEqual((o.filled,o.notional),(10,99980))
    def test_bid_does_not_vanish_with_the_others(self):
        p,o=self.rest();p.receive(ev(2,2*NS-1,2*NS,((9998,0),(9990,1000)),()));self.assertEqual(o.status,"resting")
        p.receive(ev(3,2*NS+1,2*NS+5,(),((9998,500),)));self.assertEqual(o.filled,10)   # market now offers at our price
    def test_touch_still_does_not_fill(self):
        p,o=self.rest();p.receive(ev(2,2*NS-1,2*NS,kind="trade",native_side="buy",trade_lots=1000,trade_price_ticks=9998));self.assertEqual(o.filled,0)
        p.receive(ev(3,2*NS+1,2*NS+2,kind="trade",native_side="sell",trade_lots=9999,trade_price_ticks=9990));self.assertEqual(o.filled,0)
class AflowFixes(unittest.TestCase):
    def test_one_outlier_cannot_wreck_the_baseline(self):
        i=aflow.generate(11,0);g=aflow.validate(i);s=aflow.partitions(i,g);m=aflow.train(i,s["train"][1]);x=i.x.copy();x[120*288+50,4]=73707.
        from dataclasses import replace
        a=aflow.assess(i,m,*s["test"])["errb"].mean();b=aflow.assess(replace(i,x=x),m,*s["test"])["errb"].mean();self.assertLess(b/a,1.02)
    def test_no_trades_on_good_data_is_a_rejection(self):self.assertEqual(aflow.run(11,0)["gate"]["status"],"rejected_no_trades")
@unittest.skipUnless(NEW,"new module")
class Gate(unittest.TestCase):
    def good(self):
        e=lambda l,p=.001,u="bp_per_scheduled":dict(lower=l,p=p,unit=u);b=dict(coverage=.995,completed_trades=200,severe_net=.1,unresolved_bounded=True)
        return {"QH":dict(b,endpoints={"net":e(1.5),"vs_shift":e(.5)}),"A-FLOW":dict(b,endpoints={"mse_reduction":e(.02,u="fraction"),"net":e(.2),"vs_baseline":e(.1)})}
    def test_pass_and_strict_margins(self):
        from gate import decide
        self.assertEqual({k:v["status"] for k,v in decide(self.good()).items()},{"QH":"APPROVE","A-FLOW":"APPROVE"})
        s=self.good();s["QH"]["endpoints"]["net"]["lower"]=1.0;self.assertEqual(decide(s)["QH"]["status"],"REJECT")
        s=self.good();s["QH"]["severe_net"]=0.;self.assertEqual(decide(s)["QH"]["status"],"REJECT")
    def test_bad_inputs_in_any_position(self):
        from gate import decide
        for name in ("net","vs_shift"):
            for bad in (float("nan"),-.5,1.5,True,None,"0.01",np.float64(.01)):
                s=self.good();s["QH"]["endpoints"][name]["p"]=bad
                with self.subTest(name=name,bad=bad),self.assertRaises(ValueError):decide(s)
        s=self.good();del s["QH"]["endpoints"]["vs_shift"]
        with self.assertRaises(ValueError):decide(s)
        s=self.good();s["QH"]["endpoints"]["net"]["unit"]="usd"
        with self.assertRaises(ValueError):decide(s)
        s=self.good();del s["A-FLOW"]
        with self.assertRaises(ValueError):decide(s)
    def test_no_trades_versus_no_data(self):
        from gate import decide
        s=self.good();s["QH"]["completed_trades"]=0;s["A-FLOW"]["coverage"]=.5;self.assertEqual([v["status"] for v in decide(s).values()],["REJECT_NO_TRADES","UNGRADABLE"])
    def test_bootstrap_and_bounds(self):
        from gate import joint_bootstrap,bound_unresolved
        x=np.random.default_rng(1).normal(3,2,90);r=joint_bootstrap({"net":x,"vs_shift":x-1},{"net":1.,"vs_shift":.25});self.assertGreater(r["net"]["lower"],1);self.assertAlmostEqual(r["net"]["lower"]-r["vs_shift"]["lower"],1,places=9)
        for flat in (np.zeros(90),np.full(90,2.),np.full(90,2.)+np.random.default_rng(0).normal(0,1e-13,90)):
            with self.assertRaises(ValueError):joint_bootstrap({"net":flat},{"net":0.})
        self.assertEqual(list(bound_unresolved([5.,float("nan")],[False,True],-150)),[5.,-150.])
@unittest.skipUnless(NEW,"new module")
class Quotes(unittest.TestCase):
    def test_all(self):
        from quotes import asof,exit_index,bar_closes,tied_group_price
        U=1_000_000;r=np.array([10,10,40,200])*U;x=r-1000
        self.assertEqual(asof(r,x,35*U),1);self.assertIsNone(asof(r,x,150*U));self.assertIsNone(asof(r,x,10*U))
        self.assertEqual(exit_index(r,x,35*U,300*U,lambda i:i>=3),(3,200*U));self.assertEqual(exit_index(r,x,35*U,100*U,lambda i:i>=3),(None,100*U))
        c=bar_closes(r,np.array([1.,2.,3.,4.]),np.array([20,60,150,210])*U);self.assertEqual(list(c[:2]),[2,3]);self.assertTrue(math.isnan(c[2]))
        self.assertEqual((tied_group_price([5,7],True),tied_group_price([5,7],False)),(7,5))
if __name__=="__main__":unittest.main(verbosity=1)
