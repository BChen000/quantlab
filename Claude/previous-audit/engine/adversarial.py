"""New adversarial probes against the ORIGINAL code. Prints observations."""
import sys,time;sys.path.insert(0,"orig")
from replay import *;from passive import PassiveReplay
import numpy as np
Q=NS//4
def ev(i,x,r,bids=(),asks=(),kind="delta",**k):return Event(str(i),i,i-1,x,r,r,0,kind,bids,asks,**k).pinned()
def W(cls=Replay,**k):
    o=dict(latency_ns=Q,response_ns=Q,stale_ns=NS,decision_band_bps=10,max_level_ppm=100_000);o.update(k)
    e=cls(100_000_000,**o);assert e.receive(ev(1,NS-1,NS,((9998,1000),),((10000,1000),),"snapshot"));return e
# N1 venue removed the ask 100 ms before our order arrives; we only hear about it 20 ms after
e=W();o=e.submit("buy",10);ok=e.receive(ev(2,NS+Q-NS//10,NS+Q+NS//50,(),((10000,0),(10008,1000))));r=e.terminal()
print("N1 ask left the venue at T-100ms, order arrives at T: filled",o.filled,"at",[f["price_ticks"] for f in o.fills],"accepted",ok,"integrity_ok",r["integrity_ok"])
# N3 two messages in one packet
e=W();a=e.receive(ev(2,NS+5,NS+10,(),((10000,900),)));b=e.receive(ev(3,NS+5,NS+10,(),((10000,800),)));e.receive(ev(4,NS+6,NS+11,((9998,1000),),((10000,1000),),"snapshot"));print("N3 two messages with one receipt time: first",a,"second",b,"| after a clean new snapshot integrity_ok =",e.terminal()["integrity_ok"])
# N4 unchanged live quote
e=W();e.advance(NS+int(1.2*NS));o=e.submit("buy",10);print("N4 best quote simply has not changed for 1.2 s: order",o.status,"-",o.reason)
# N6 exit misses, next entry still accepted -> stacked inventory
e=W(stale_ns=10*NS);b=e.submit("buy",10);e.advance(2*NS);s=e.submit("sell",10);n=e.submit("buy",10)
e.receive(ev(2,2*NS+5,2*NS+10,((9998,0),(9980,1000)),((10000,1000),)));e.advance(3*NS);print("N6 exit and next entry submitted together: exit",s.status,"new buy",n.status,"-> lots held",e.held)
# N2 passive: market trades straight through our bid
p=W(PassiveReplay,timeout_ns=10*NS,maker_fee_ppm=0,cancel_latency_ns=Q,stale_ns=60*NS)
o=p.submit("buy",10);p.advance(NS+Q)
p.receive(ev(2,2*NS-1,2*NS,kind="trade",native_side="buy",trade_lots=5000,trade_price_ticks=9997))
p.receive(ev(3,2*NS+1,2*NS+5,((9998,0),(9990,1000)),((10000,0),(9992,1000))))
print("N2 5000 lots print BELOW our resting bid of 9998: filled",o.filled,"status",o.status,"-",o.reason)
# speed
e=Replay(100_000_000,latency_ns=Q,response_ns=1,stale_ns=NS,max_level_ppm=100_000);e.receive(ev(1,NS-1,NS,((9998,1000),),((10000,1000),),"snapshot"))
def rate(n,start):
    t=time.time()
    for i in range(start,start+n):e.receive(ev(i,NS+i*1000,NS+i*1000+1,((9998,1000+i%7),)))
    return n/(time.time()-t)
r0=rate(20000,2)
for _ in range(2000):e.orders.append(Order(0,"buy",1,0,0,status="filled"))
r1=rate(5000,20002);print(f"N10 speed {r0:,.0f} events/s empty, {r1:,.0f} events/s once 2,000 past orders exist")
