"""Synthetic-only fixed-landmark bid-replenishment fixture. No real-feed parser or market I/O.
State is an invented matched-event representation. A future native adapter must independently
prove trade/book linkage and availability; missing, ambiguous or post-cutoff matches fail closed.
"""
from dataclasses import dataclass
from decimal import Decimal
import unittest

@dataclass(frozen=True)
class Match:
    seq:int
    sell_id:str
    trade_receipt:int
    delta_receipt:int
    price:int
    before:int
    executed:int
    after:int

@dataclass(frozen=True)
class Window:
    start:int
    decision:int
    anchor_mid:int
    levels:tuple # fixed bid prices and sizes at start (synthetic snapshot)
    matches:tuple
    complete:bool=True

def as_int(x,positive=False):
    return type(x) is int and (x>0 if positive else x>=0)

def refill_feature(w,band_bp=20):
    # Only an explicitly complete, fixed pre-decision interval is admissible.
    if type(w) is not Window or w.complete is not True or not all(as_int(x,True) for x in (w.start,w.decision,w.anchor_mid,band_bp)) or w.start>=w.decision or band_bp>=10000:
        raise ValueError("unverified window")
    if type(w.levels) is not tuple or type(w.matches) is not tuple:
        raise ValueError("malformed window")
    depth={}
    for p,q in w.levels:
        if not as_int(p,True) or not as_int(q,True) or p>=w.anchor_mid or p in depth:
            raise ValueError("invalid landmark snapshot")
        depth[p]=q
    fixed={p for p in depth if p*10000>=w.anchor_mid*(10000-band_bp)}
    d0=sum(depth[p] for p in fixed)
    if not d0:return None
    seen=set();prev=0;previous_receipt=w.start;refill=executed=unexplained=0
    for m in w.matches:
        if type(m) is not Match or not all(as_int(x) for x in (m.seq,m.trade_receipt,m.delta_receipt,m.price,m.before,m.executed,m.after)) or not as_int(m.executed,True) or not isinstance(m.sell_id,str) or not m.sell_id:
            raise ValueError("invalid match")
        if m.seq!=prev+1 or m.sell_id in seen:
            raise ValueError("missing or duplicate match")
        if not w.start<=m.trade_receipt<=m.delta_receipt<w.decision or m.delta_receipt<previous_receipt:
            raise ValueError("future/late/out-of-order link")
        if m.price not in depth or depth[m.price]!=m.before or m.executed>m.before:
            raise ValueError("unreconciled matched depth")
        prev=m.seq;seen.add(m.sell_id);previous_receipt=m.delta_receipt
        residual=m.after-(m.before-m.executed)
        if m.price in fixed:
            executed+=m.executed
            refill+=max(residual,0)
            unexplained+=max(-residual,0)
        depth[m.price]=m.after
    if not executed:return None
    return {"matched_sell_lots":executed,"lower_bound_replenish_lots":refill,
            "unexplained_removals_lots":unexplained,"anchor_depth_lots":d0,
            "replenish_fraction":Decimal(refill)/Decimal(executed),
            "net_refill_per_initial_depth":Decimal(refill-unexplained)/Decimal(d0)}

def make(*matches,complete=True):
    return Window(10,100,10000,((9990,20),(9970,30)),tuple(matches),complete)

class TestReplenishment(unittest.TestCase):
    def test_known_refill(self):
        w=make(Match(1,"s1",20,25,9990,20,6,18),Match(2,"s2",30,35,9990,18,5,12))
        r=refill_feature(w)
        self.assertEqual((r["matched_sell_lots"],r["lower_bound_replenish_lots"],r["unexplained_removals_lots"]),(11,4,1))
        self.assertEqual(r["net_refill_per_initial_depth"],Decimal(3)/20)
    def test_missing_or_future_match(self):
        for x in (make(Match(2,"s",20,25,9990,20,6,18)),make(Match(1,"s",90,100,9990,20,6,18)),make(Match(1,"s",20,25,9990,20,6,18),complete=False),make(Match(1,"s",20,25,9990,20,21,1))):
            with self.assertRaises(ValueError):refill_feature(x)
    def test_duplicates_and_depth(self):
        with self.assertRaises(ValueError):refill_feature(make(Match(1,"s",20,25,9990,20,5,15),Match(2,"s",30,35,9990,15,5,10)))
        with self.assertRaises(ValueError):refill_feature(make(Match(1,"s",20,25,9990,30,5,25)))
    def test_fixed_band_and_unknown(self):
        self.assertIsNone(refill_feature(make(Match(1,"s",20,25,9970,30,10,30))))
        self.assertIsNone(refill_feature(make()))
    def test_net_negative(self):
        r=refill_feature(make(Match(1,"s",20,25,9990,20,4,12)))
        self.assertEqual(r["lower_bound_replenish_lots"],0);self.assertEqual(r["net_refill_per_initial_depth"],Decimal("-0.2"))

if __name__=="__main__":unittest.main(verbosity=2)
