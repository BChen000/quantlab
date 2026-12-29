from dataclasses import replace
import unittest
from replay import Replay, Event, Instrument, aggressor, imbalance, digest, NS

def evt(seq,t,kind="snapshot",prev=None,bids=((99,10),),asks=((101,10),),**kw):
    if kind=="trade":bids=asks=()
    return Event(str(seq),seq,seq-1 if prev is None else prev,t-1,t,t,0,kind,bids,asks,**kw).pinned()
def world(**kw):
    r=Replay(100000,**kw); assert r.receive(evt(1,NS));return r

class Tests(unittest.TestCase):
    def test_sides_and_zero(self):
        self.assertEqual(3*aggressor("coinbase","sell")+aggressor("coinbase","buy"),2)
        self.assertEqual(3*aggressor("kraken","buy")+aggressor("kraken","sell"),2)
        self.assertEqual(imbalance(2,4),.5);self.assertIsNone(imbalance(0,0))
        with self.assertRaises(ValueError):aggressor("coinbase","unknown")
    def test_book_sequence_and_recovery(self):
        r=world();o=r.submit("buy",3)
        self.assertFalse(r.receive(evt(3,NS+1,"delta",bids=(),asks=((101,8),))))
        self.assertEqual(o.status,"rejected")
        self.assertFalse(r.receive(evt(4,NS+2,"delta",bids=(),asks=((101,7),))))
        self.assertTrue(r.receive(evt(5,NS+3)));self.assertTrue(r.valid)
        self.assertEqual(r.held,0);self.assertFalse(r.terminal()["integrity_ok"])
    def test_duplicate_and_conflict(self):
        r=world();event=evt(2,NS+1,"delta",bids=(),asks=((101,8),))
        self.assertTrue(r.receive(event))
        self.assertTrue(r.receive(evt(3,NS+2,"trade",native_side="sell",trade_lots=3,trade_price_ticks=101)))
        self.assertTrue(r.receive(replace(event,receipt_ns=NS+3,mono_ns=NS+3)))
        self.assertEqual(r.seq,3)
        c=replace(event,receipt_ns=NS+4,mono_ns=NS+4,asks=((101,9),)).pinned()
        self.assertFalse(r.receive(c));self.assertFalse(r.valid)
    def test_clocks_and_units(self):
        for changes in ({"exchange_ns":3*NS},{"uncertainty_ns":999999},{"market":"BTC-USDT"},{"scale":"wrong"},{"asks":((101,1.5),)},{"asks":((99,1),)}):
            r=world();e=replace(evt(2,2*NS,"delta",bids=(),asks=((101,9),)),**changes).pinned()
            self.assertFalse(r.receive(e));self.assertFalse(r.valid)
        with self.assertRaises(ValueError):Replay(10000,instrument=Instrument(kind="perp"))
        r=world();self.assertFalse(r.receive(evt(2,NS-1,"delta")))
    def test_stale_and_latency(self):
        r=world(latency_ns=3*NS,stale_ns=2*NS);o=r.submit("buy",2)
        r.advance(2*NS);self.assertEqual(o.filled,0);self.assertEqual(o.status,"pending")
        r.advance(4*NS);self.assertEqual(o.status,"rejected");self.assertEqual(r.held,0)
    def test_depth_disappears_and_shared_liquidity(self):
        r=world()
        a=r.submit("buy",6);b=r.submit("buy",6)
        self.assertTrue(r.receive(evt(2,2*NS,"delta",bids=(),asks=((101,7),(103,2)))))
        self.assertEqual((a.filled,b.filled),(6,3))
        self.assertEqual((a.status,b.status),("filled","partial"))
        self.assertEqual([f["price_ticks"] for f in b.fills],[101,103])
        self.assertEqual(sum(f["lots"] for o in (a,b) for f in o.fills if f["price_ticks"]==101),7)
        r.advance(3*NS)
        self.assertTrue(r.receive(evt(3,3*NS+1,"delta",bids=(),asks=((101,7),(103,2)))))
        o=r.submit("buy",1);r.advance(4*NS+1);self.assertEqual(o.status,"unfilled")
    def test_self_financing_exact_reference(self):
        r=world();a=r.submit("buy",3);r.advance(2*NS);r.advance(3*NS);b=r.submit("sell",3);r.advance(4*NS)
        # Independent reference: 3*101 ask, 3*99 bid, ceil(.001*notional) each side.
        self.assertEqual((a.notional,b.notional),(303,297))
        self.assertEqual(r.cash,100000-303-1+297-1);self.assertEqual(r.held,0)
        result=r.terminal();self.assertEqual(result["fees_atoms"],2)
        self.assertEqual(result["attempts"],2);self.assertEqual(result["residual_lots"],0)
        previous="0"*64
        for row in r.audit:
            self.assertEqual(row["previous"],previous);self.assertEqual(digest({k:v for k,v in row.items() if k!="hash"}),row["hash"]);previous=row["hash"]
    def test_cash_insufficient_and_no_short(self):
        r=Replay(203);r.receive(evt(1,NS));o=r.submit("buy",3);r.advance(2*NS)
        self.assertEqual(o.filled,2);self.assertEqual(r.cash,0)
        r.advance(3*NS);s=r.submit("sell",5);r.advance(4*NS)
        self.assertEqual(s.filled,2);self.assertEqual(r.held,0)
    def test_passive_cancel_response(self):
        r=world();p=r.submit("buy",4,"passive");self.assertEqual(p.status,"rejected");self.assertEqual(p.filled,0)
        r.advance(2*NS);o=r.submit("buy",4);self.assertTrue(r.cancel(o));r.advance(3*NS)
        self.assertEqual(o.status,"cancelled")
        with self.assertRaisesRegex(ValueError,"response"):r.decision_view(NS)
        r.advance(4*NS);self.assertEqual(r.decision_view(NS)["held_lots"],0)
    def test_feature_causality(self):
        r=world();q=world()
        for x in (r,q):
            x.receive(evt(2,NS+1,"trade",native_side="sell",trade_lots=3,trade_price_ticks=101))
            with self.assertRaises(ValueError):x.decision_view(1)
            x.receive(evt(3,NS+2,"delta",bids=(),asks=((101,9),)))
            x.advance(NS+3)
        before=r.decision_view(3)
        self.assertEqual(before,q.decision_view(3))
        r.receive(evt(4,NS+4,"trade",native_side="buy",trade_lots=1,trade_price_ticks=99))
        q.receive(evt(4,NS+4,"trade",native_side="sell",trade_lots=50,trade_price_ticks=101))
        self.assertEqual(before["signed_lots"],3);self.assertEqual(before["seq"],3)
        self.assertEqual(r.audit[:3],q.audit[:3])
    def test_gap_resets_feature_coverage(self):
        r=world()
        r.receive(evt(2,NS+1,"trade",native_side="sell",trade_lots=3,trade_price_ticks=101))
        self.assertFalse(r.receive(evt(4,NS+2,"delta",bids=(),asks=((101,9),))))
        self.assertTrue(r.receive(evt(5,NS+3)))
        r.advance(NS+4)
        with self.assertRaisesRegex(ValueError,"coverage"):r.decision_view(4)
        self.assertEqual(r.decision_view(1)["total_lots"],0)
    def test_trade_without_book_delta_blocks_arrival(self):
        r=world();o=r.submit("buy",1)
        r.receive(evt(2,NS+1,"trade",native_side="buy",trade_lots=1,trade_price_ticks=99))
        r.advance(2*NS);self.assertEqual(o.status,"rejected")
    def test_decision_band_and_level_cap(self):
        r=world(max_level_ppm=500_000,decision_band_bps=100)
        a=r.submit("buy",6);b=r.submit("buy",6)
        r.receive(evt(2,2*NS,"delta",bids=(),asks=((101,10),(103,10))))
        self.assertEqual((a.filled,b.filled),(5,0))
        self.assertEqual(a.decision_price_ticks,101)
        self.assertEqual(a.band_bps,100)
    def test_residual_terminal(self):
        r=world();o=r.submit("buy",3);r.advance(2*NS)
        result=r.terminal();self.assertEqual(result["residual_lots"],3)
        self.assertEqual(result["indicative_mark_atoms"],r.cash+3*99)
        self.assertIn("not liquidation",result["mark_kind"])
        with self.assertRaises(ValueError):r.advance(3*NS)
    def test_late_exchange_book_not_fresh_at_receipt(self):
        r=world(stale_ns=2*NS)
        e=replace(evt(2,5*NS,"delta",bids=(),asks=((101,9),)),exchange_ns=NS).pinned()
        self.assertTrue(r.receive(e)); self.assertEqual(r.submit("buy",1).status,"rejected")
    def test_malformed_attempt_is_retained(self):
        r=world();o=r.submit("buy","three");self.assertEqual(o.status,"rejected");self.assertEqual(r.terminal()["attempts"],1)
    def test_no_stale_terminal_mark(self):
        r=world(stale_ns=2*NS);r.submit("buy",3);r.advance(2*NS);r.advance(5*NS)
        self.assertIsNone(r.terminal()["indicative_mark_atoms"])
if __name__=="__main__":unittest.main(verbosity=2)
