from random import Random
from decimal import Decimal, ROUND_CEILING
from replay import Replay, Instrument, Event, NS
def fee(n, ppm):
    return int((Decimal(n)*Decimal(ppm)/Decimal(1000000)).to_integral_value(rounding=ROUND_CEILING))
rng=Random(26122027)
count=0
for i in range(500):
    initial=rng.randint(200,100000)
    ppm=rng.choice([0,1000,4000,8000,12000])
    bids=tuple((p,rng.randint(1,30)) for p in [99,98,97])
    asks=tuple((p,rng.randint(1,30)) for p in [101,102,103])
    cap=rng.choice([100_000,500_000,1_000_000]); band=rng.choice([0,100,500])
    r=Replay(initial,instrument=Instrument(fee_ppm=ppm),max_level_ppm=cap,decision_band_bps=band)
    assert r.receive(Event('snap',1,0,NS-1,NS,NS,0,'snapshot',bids,asks).pinned())
    sizes=[rng.randint(1,40),rng.randint(1,40)]
    o=[r.submit('buy',s) for s in sizes]
    r.advance(2*NS)
    cash=initial; held=0; fees=0
    available={p:q*cap//1_000_000 for p,q in asks}
    for order,qty in zip(o,sizes):
        expected=[]
        for p,q in asks:
            if p*10000>asks[0][0]*(10000+band):break
            n=0
            while n<available[p] and n<qty and (p*(n+1)+fee(p*(n+1),ppm))<=cash:n+=1
            if n:
                expected.append((p,n,fee(p*n,ppm)))
                cash-=p*n+fee(p*n,ppm);fees+=fee(p*n,ppm);held+=n;qty-=n;available[p]-=n
        actual=[(f['price_ticks'],f['lots'],f['fee_atoms']) for f in order.fills]
        assert actual==expected,(i,actual,expected)
    assert (r.cash,r.held,r.total_fees)==(cash,held,fees)
    r.advance(3*NS)
    qty=rng.randint(1,50); s=r.submit('sell',qty);r.advance(4*NS)
    expected=[]
    for p,q in bids:
        if p*10000<bids[0][0]*(10000-band):break
        n=min(q*cap//1_000_000,qty,held)
        if n:
            expected.append((p,n,fee(p*n,ppm)))
            cash+=p*n-fee(p*n,ppm);fees+=fee(p*n,ppm);held-=n;qty-=n
    assert [(f['price_ticks'],f['lots'],f['fee_atoms']) for f in s.fills]==expected,(i,s.fills,expected)
    report=r.terminal();assert (report['cash_atoms'],report['residual_lots'],report['fees_atoms'])==(cash,held,fees)
    count+=1
print('Independent randomized exact decimal accounting: PASS', count, 'synthetic books; 1500 attempted orders')
