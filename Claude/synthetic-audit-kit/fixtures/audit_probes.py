"""Synthetic probes for QuantLab's archived 2026-12-27 source. No prices or file I/O.

Use a reviewed copy under an offline OS boundary. This diagnostic prints what
happened. Its exit status is not a trading, statistical or release decision.
"""
from decimal import Decimal as D
from math import isfinite

def run(r, s):
    second = r.NS
    quarter = second // 4
    def event(i, t, bids=(), asks=(), kind='delta', **extra):
        return r.Event(str(i), i, i-1, t-1, t, t, 0, kind, bids, asks, **extra).pinned()
    def world(fee=0, scale=1):
        engine = r.Replay(100_000_000, instrument=r.Instrument(fee_ppm=fee, tick_lot_atoms=scale),
                          latency_ns=quarter, response_ns=quarter, stale_ns=second,
                          decision_band_bps=10, max_level_ppm=100_000)
        if not engine.receive(event(1, second, ((9998, 1000),), ((10000, 1000),), 'snapshot')):
            raise RuntimeError('initial fixture failed')
        return engine

    def tied(receive_first):
        engine = world()
        order = engine.submit('buy', 10)
        t = second + quarter
        change = event(2, t, asks=((10000, 0), (10020, 1000)))
        if not receive_first:
            engine.advance(t)
        accepted = engine.receive(change)
        engine.advance(t)
        return accepted, order.filled, engine.terminal()['integrity_ok']
    print('TIE (event accepted, filled lots, integrity) event first / clock first',
          tied(True), tied(False))

    e = world()
    e.advance(3*second)
    try:
        e.decision_view(second)
        prior = 'available'
    except ValueError:
        prior = 'stale'
    e.receive(event(2, 3*second+1, bids=((9990, 0),)))
    order = e.submit('buy', 10)
    e.advance(3*second+1+quarter)
    print('AGE before / after deleting absent bid (unchanged old ask)', prior, order.filled, 'lots')
    e = world()
    e.receive(event(2, second+1, kind='trade', native_side='sell', trade_lots=1000,
                    trade_price_ticks=10000))
    e.receive(event(3, second+2, bids=((9998, 950),)))
    o = e.submit('buy', 10)
    e.advance(second+2+quarter)
    print('TRADE observed at full ask size then only bid changed, ask lots filled', o.filled)

    e = world(4000)
    buy = e.submit('buy', 10)
    e.advance(second+2*quarter)
    sale = e.submit('sell', 10)
    e.advance(second+3*quarter)
    report = e.terminal()
    unrounded = D('0.01') * (D(9998)*D('0.996')-D(10000)*D('1.004'))
    print('FEE unrounded USD', unrounded, 'replay USD', D(report['cash_atoms']-100_000_000)/1000,
          'entry and exit fee atoms', buy.fees, sale.fees)

    try:
        e = world(4000, 1.0)
        e.submit('buy', 10)
        e.advance(second+quarter)
        print('UNIT 1.0 accepted, cash type', type(e.cash).__name__)
    except (ValueError, TypeError):
        print('UNIT 1.0 rejected')

    def decision(label, family):
        try:
            result = s.family_decision([family, [(None, 0.1)]])
            print(label, 'first family passes', result[0][0], 'adjusted p', result[1][0])
        except (ValueError, KeyError, TypeError) as exc:
            print(label, 'rejected', type(exc).__name__)
    great = {'p':0.001, 'lower':2.0}
    missing_p = {'p':float('nan'), 'lower':0.5}
    decision('ONE ENDPOINT only absolute net provided', [(great,1.0)])
    decision('INVALID P invalid second p', [(great,1.0),(missing_p,0.25)])
    decision('INVALID P invalid first p', [(missing_p,0.25),(great,1.0)])
    decision('CONTROL explicit missing comparison', [(great,1.0),(None,0.25)])
    # No randomness, costs and no tick rounding, mid price unchanged.
    credit = D(1_000)*D('0.9998')*D('0.992')
    debit = D(1_000)*D('1.0002')*D('1.008')
    print('DENOMINATORS no rounding, bp per 1000 target / per all-in debit',
          (credit-debit)*10, ((credit-debit)*10_000/debit).quantize(D('.000001')))
    print('SIZE $1,000 buys at $100,020, integer .001 BTC lots before fees',
          int(D(1000)//(D(100020)*D('.001'))), 'vs 10 lots at decision mid of $100,000')

if __name__ == '__main__':
    import replay
    import synthetic_statistical_gate
    run(replay, synthetic_statistical_gate)
