"""Proposed release requirements against the saved synthetic candidate.

These are intentionally stricter than some generic helpers. Keep a failure
visible until the corresponding contract is enforced at a tested boundary.
Use a reviewed copy, an offline OS boundary and no market data.
"""
import unittest
from decimal import Decimal
import replay as r
import synthetic_statistical_gate as s

def scenario():
    obj = r.Replay(100_000_000, instrument=r.Instrument(fee_ppm=4000),
                   latency_ns=r.NS//4, response_ns=r.NS//4, stale_ns=r.NS,
                   decision_band_bps=10, max_level_ppm=100_000)
    snap = r.Event('1',1,0,r.NS-1,r.NS,r.NS,0,'snapshot',
                   ((9998,1000),),((10000,1000),)).pinned()
    if obj.receive(snap) is not True:
        raise RuntimeError('broken initial fixture')
    return obj

class Contracts(unittest.TestCase):
    def test_tie_event_before_arrival(self):
        for advance_first in (False, True):
            with self.subTest(advance_first=advance_first):
                e = scenario()
                order = e.submit('buy',10)
                t = r.NS+r.NS//4
                update = r.Event('2',2,1,t-1,t,t,0,'delta',(),((10000,0),(10020,1000))).pinned()
                if advance_first:
                    e.advance(t)
                accepted = e.receive(update)
                result = e.terminal()
                if advance_first and not result['integrity_ok']:
                    continue  # Explicit invalidation acceptable if no result can be graded.
                self.assertTrue(accepted and result['integrity_ok'])
                self.assertEqual(order.filled,0, 'old ask filled in a supposedly valid run')

    def test_exact_quote_atoms(self):
        e = scenario()
        buy = e.submit('buy',10)
        e.advance(r.NS+r.NS//2)
        sell = e.submit('sell',10)
        e.advance(r.NS+3*r.NS//4)
        result = e.terminal()
        self.assertEqual((buy.filled,sell.filled,result['residual_lots']),(10,10,0))
        self.assertEqual((buy.fees,sell.fees),(400,400))
        self.assertEqual(Decimal(result['cash_atoms']-100_000_000)/1000,Decimal('-0.820'))

    def test_integer_units_only(self):
        for value in (1.0,True):
            with self.subTest(value=value):
                with self.assertRaises((ValueError,TypeError)):
                    r.Replay(100_000_000,instrument=r.Instrument(tick_lot_atoms=value))

    @staticmethod
    def qh(endpoints):
        # Map family 1 to QH and family 2 to A-FLOW. Both are synthetic.
        # Keep a complete placeholder structure for the losing family.
        try:
            verdicts,_ = s.family_decision([endpoints,[(None,.01),(None,.1),(None,.05)]])
            return verdicts[0]
        except (ValueError,TypeError):
            return False

    def test_missing_qh_endpoint_cannot_pass(self):
        self.assertFalse(self.qh([({'p':.001,'lower':2.0},1.0)]))

    def test_bad_p_cannot_hide_behind_max(self):
        strong = ({'p':.001,'lower':2.0},1.0)
        for p in (float('nan'), -0.5):
            with self.subTest(p=p):
                self.assertFalse(self.qh([strong,({'p':p,'lower':0.50},0.25)]))

    def test_valid_endpoint_helper_controls(self):
        strong = ({'p':.001,'lower':2.0},1.0)
        self.assertTrue(self.qh([strong,({'p':.002,'lower':.5},.25)]))
        self.assertFalse(self.qh([strong,(None,.25)]))
        self.assertFalse(self.qh([strong,({'p':.002,'lower':.25},.25)]))

    def test_signed_flow(self):
        signed = 3*r.aggressor('coinbase','sell')+r.aggressor('coinbase','buy')
        self.assertEqual(r.imbalance(signed,4),.5)
        self.assertIsNone(r.imbalance(0,0))

if __name__ == '__main__':
    unittest.main(verbosity=2)
