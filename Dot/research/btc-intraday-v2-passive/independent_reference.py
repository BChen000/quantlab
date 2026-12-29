"""Independent exact fixture oracle: integer queue arithmetic, rational fees."""
from fractions import Fraction
from math import ceil
from test_passive import world,event,trade

# Arrival 5 ahead; trade 2 then unknown cancellation to 1 (ignore);
# observed growth +3 ahead; 4-lot print clears only queue, next 3 fills;
# then 2 remaining cross capped 1 each on two ask levels.
r=world();o=r.submit("buy",5);r.advance(110)
r.receive(trade(2,112,2))
r.receive(event(3,113,"delta",bids=((99,1),),asks=()))
r.receive(event(4,114,"delta",bids=((99,4),),asks=()))
r.receive(trade(5,116,4))
r.receive(trade(6,118,5))
r.receive(event(7,120,"delta",bids=(),asks=((101,1),(102,1))))
r.advance(148)
ahead=5; filled=0
for displayed_growth,aggressive_sell in [(0,2),(3,0),(0,4),(0,5)]:
    ahead+=displayed_growth
    excess=max(0,aggressive_sell-ahead)
    ahead=max(0,ahead-aggressive_sell)
    filled+=min(5-filled,excess)
assert filled==3
expected=[(99,filled,"maker"),(101,1,"taker"),(102,1,"taker")]
assert [(f["price_ticks"],f["lots"],f["classification"]) for f in o.fills]==expected
fees=sum(ceil(Fraction(p*q,2000 if k=="maker" else 1000)) for p,q,k in expected)
assert r.cash==10000-sum(p*q for p,q,k in expected)-fees
assert r.held==5 and r.total_fees==fees
assert r.terminal()["orders"][0]["fees"]==fees
print("Independent Fraction oracle: 3 fills, 5 lots; exact queue, maker/taker fees, cash, inventory and terminal aggregate matched.")
