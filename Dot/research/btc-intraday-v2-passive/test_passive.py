import unittest
from dataclasses import replace
from passive import PassiveReplay
from replay import Event,digest

def event(seq,t,kind="snapshot",bids=((99,5),),asks=((101,9),),**kw):
    if kind=="trade":bids=asks=()
    return Event(str(seq),seq,seq-1,t-1,t,t,0,kind,bids,asks,**kw).pinned()
def trade(seq,t,q,price=99,side="buy"):
    return event(seq,t,"trade",native_side=side,trade_lots=q,trade_price_ticks=price)
def world(cash=10000,**kw):
    opts=dict(timeout_ns=20,maker_fee_ppm=500,latency_ns=10,response_ns=3,cancel_latency_ns=5,stale_ns=1000)
    opts.update(kw);r=PassiveReplay(cash,**opts);assert r.receive(event(1,100));return r
class Cases(unittest.TestCase):
    def test_arrival_depth_no_touch(self):
        r=world();o=r.submit("buy",3);r.receive(event(2,109,"delta",bids=((99,8),),asks=()))
        self.assertEqual(o.filled,0);r.advance(110);self.assertEqual(o.queue_ahead,8)
        r.receive(event(3,111,"delta",bids=((99,1),),asks=()))
        self.assertEqual(o.queue_ahead,8);self.assertEqual(o.filled,0)
        r.receive(trade(4,113,8));self.assertEqual(o.filled,0)
        r.receive(trade(5,115,2));self.assertEqual(o.filled,2)
    def test_priority_increases_and_wrong_prints(self):
        r=world();o=r.submit("buy",3);r.advance(110)
        r.receive(event(2,111,"delta",bids=((99,9),),asks=()))
        self.assertEqual(o.queue_ahead,9)
        r.receive(trade(3,113,100,side="sell"));r.receive(trade(4,114,100,price=98));self.assertEqual(o.filled,0)
        r.receive(trade(5,115,10));self.assertEqual((o.queue_ahead,o.filled),(0,1))
    def test_duplicate_trade(self):
        r=world();o=r.submit("buy",5);r.advance(110);e=trade(2,112,6);r.receive(e)
        r.receive(replace(e,receipt_ns=113,mono_ns=113));self.assertEqual(o.filled,1)
    def test_exchange_clock_entry_tie(self):
        r=world();o=r.submit("buy",2);r.advance(110)
        r.receive(trade(2,111,100));self.assertEqual((o.queue_ahead,o.filled),(5,0))
    def test_post_only_arrival_changed_bid(self):
        r=world();o=r.submit("buy",2);r.receive(event(2,109,"delta",bids=((100,2),),asks=()))
        r.advance(110);self.assertEqual(o.status,"rejected")
    def test_partial_timeout_exact_account(self):
        r=world();o=r.submit("buy",5);r.advance(110);r.receive(trade(2,112,7))
        self.assertEqual((o.filled,o.fees),(2,1))
        r.receive(event(3,120,"delta",bids=(),asks=((101,2),)))
        r.advance(135);self.assertEqual(o.status,"cross_pending")
        r.advance(147);self.assertEqual(o.filled,2)
        r.advance(148);self.assertEqual((o.filled,o.maker_lots,o.taker_lots,o.fees),(4,2,2,2))
        self.assertEqual(r.cash,10000-198-1-202-1);self.assertEqual(r.terminal()["residual_lots"],4)
    def test_timeout_guard_trade_only(self):
        r=world();o=r.submit("buy",5);r.advance(110);r.receive(trade(2,112,7))
        r.advance(140);self.assertEqual((o.status,o.filled),("partial",2))
    def test_snapshot_during_cross(self):
        r=world();o=r.submit("buy",4);r.advance(135)
        r.receive(event(2,140));r.advance(148);self.assertEqual((o.status,o.filled),("cancelled",0))
    def test_terminal_rejects_corrupted_aggregate(self):
        r=world();o=r.submit("buy",4);r.advance(148);o.notional+=1
        with self.assertRaises(RuntimeError):r.terminal()
    def test_timeout_band(self):
        r=world(decision_band_bps=100);o=r.submit("buy",4);r.advance(110)
        r.receive(event(2,120,"delta",bids=(),asks=((101,0),(104,9))))
        r.advance(148);self.assertEqual((o.status,o.filled),("unfilled",0))
    def test_cancel_race_before_effective_and_tie(self):
        r=world();o=r.submit("buy",5);r.advance(110);r.advance(120);r.cancel(o)
        r.receive(trade(2,124,6));self.assertEqual(o.filled,1)
        r.receive(trade(3,125,100));self.assertEqual((o.status,o.filled),("partial",1))
    def test_cancel_pre_entry_and_cross_race(self):
        r=world();o=r.submit("buy",5);r.cancel(o);r.advance(110);self.assertEqual(o.status,"cancelled")
        r=world();o=r.submit("buy",5);r.advance(135);r.advance(146);r.cancel(o)
        r.advance(148);self.assertEqual((o.status,o.filled),("filled",5))
        r=world();o=r.submit("buy",5);r.advance(135);r.advance(143);r.cancel(o)
        r.advance(148);self.assertEqual((o.status,o.filled),("cancelled",0))
    def test_gap_and_snapshot_reset_no_cross(self):
        r=world();o=r.submit("buy",5);r.advance(110);self.assertFalse(r.receive(trade(3,115,100)))
        r.receive(event(4,116));r.advance(200);self.assertEqual(o.filled,0)
        self.assertFalse(r.terminal()["integrity_ok"])
        r=world();o=r.submit("buy",5);r.advance(110);r.receive(event(2,115));r.advance(200)
        self.assertEqual((o.status,o.filled),("cancelled",0))
    def test_price_removed_and_stale(self):
        r=world();o=r.submit("buy",5);r.advance(110)
        r.receive(event(2,115,"delta",bids=((99,0),(98,5)),asks=()))
        self.assertEqual(o.status,"cancelled")
        r=world(stale_ns=15);o=r.submit("buy",5);r.advance(110)
        r.receive(event(2,116,"delta",bids=((99,9),),asks=()))
        self.assertEqual(o.status,"cancelled")
    def test_single_parent_and_response_mask(self):
        r=world();o=r.submit("buy",5);b=r.submit("buy",5);self.assertEqual(b.status,"rejected")
        r.advance(110);withheld=False
        try:r.decision_view(1)
        except ValueError:withheld=True
        self.assertTrue(withheld)
        r.receive(trade(2,112,10));r.receive(event(3,113,"delta",bids=(),asks=((101,8),)))
        with self.assertRaises(ValueError):r.decision_view(1)
        r.advance(115);self.assertEqual(r.decision_view(1)["held_lots"],5)
    def test_reserve_and_terminal(self):
        r=world(cash=298);o=r.submit("buy",3);r.advance(110);self.assertEqual(o.status,"rejected")
        r=world();o=r.submit("buy",4);r.advance(110);r.receive(trade(2,112,7))
        rep=r.terminal();self.assertEqual(rep["orders"][0]["status"],"partial")
        self.assertEqual(rep["residual_lots"],2);self.assertIsNone(rep["indicative_mark_atoms"])
        previous="0"*64
        for row in r.audit:
            self.assertEqual(row["previous"],previous);self.assertEqual(digest({k:v for k,v in row.items() if k!="hash"}),row["hash"]);previous=row["hash"]
    def test_taker_shared_overlay(self):
        r=world();o=r.submit("buy",5);r.advance(148);self.assertEqual(o.taker_lots,5)
        r.advance(151);r.receive(event(2,152,"delta",bids=(),asks=((101,9),)))
        p=r.submit("buy",5);r.advance(200);self.assertEqual(p.taker_lots,4)
if __name__=="__main__":unittest.main(verbosity=2)
