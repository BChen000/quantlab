"""End-to-end planted BTC-shaped synthetic quarter-hour calendar; no real observations."""
from replay import Replay,Instrument,Event,NS
from decimal import Decimal,ROUND_CEILING
from statistics import mean
def fee(n,ppm):
    return int((Decimal(n)*Decimal(ppm)/1000000).to_integral_value(rounding=ROUND_CEILING))
def event(seq,t,mid):
    c=max(1,round(mid*.0002))
    return Event(str(seq),seq,seq-1,t-1,t,t,0,"snapshot",((mid-c,1000),),((mid+c,1000),)).pinned()
def attempt(t, gross,ppm):
    start=100000;end=round(start*(1+gross/10000))
    r=Replay(100_000_000,instrument=Instrument(fee_ppm=ppm),latency_ns=NS//4,response_ns=NS//10,stale_ns=NS,max_level_ppm=100000,decision_band_bps=10)
    assert r.receive(event(1,t,start))
    b=r.submit("buy",10);r.advance(t+NS//4);assert b.filled==10
    assert r.receive(event(2,t+60*NS,end))
    s=r.submit("sell",10);r.advance(t+60*NS+NS//4);assert s.filled==10
    report=r.terminal()
    buy=(start+max(1,round(start*.0002)))*10
    sale=(end-max(1,round(end*.0002)))*10
    expected=sale-buy-fee(buy,ppm)-fee(sale,ppm)
    assert report["cash_atoms"]-100_000_000==expected
    assert report["residual_lots"]==0 and report["integrity_ok"]
    # Denominator: requested $1000 = 1,000,000 quote atoms.
    return expected/1_000_000*10000
for gross in [0,.58,25,200]:
    vals=[]
    # 90-day × 96 per day exact synthetic schedule; deliberately planted gross shift.
    for day in range(90):
        for j in range(96):
            t=(1+day*86400+j*900)*NS
            vals.append(attempt(t,gross,8000))
    net=mean(vals)
    assert len(vals)==8640
    assert (net>1)==(gross==200)
    print(f"planted gross {gross:g}bp | all {len(vals)} synthetic opportunities | net {net:.4f}bp per requested notional | {'positive control' if gross==200 else 'reject sub-cost'}")
print("PASS 34,560 synthetic round-trips; independent Decimal cash check on all.")
