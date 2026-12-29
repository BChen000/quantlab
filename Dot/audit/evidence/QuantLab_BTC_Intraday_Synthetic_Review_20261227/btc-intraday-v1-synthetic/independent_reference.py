"""Independent synthetic reference: exact integer accounting, no provider or data access."""
from decimal import Decimal, ROUND_CEILING
from replay import Replay, Event, NS

def event(seq,t,bids,asks,kind="snapshot"):
    return Event(str(seq),seq,seq-1,t-1,t,t,0,kind,bids,asks).pinned()
def fee(n):
    return int((Decimal(n)*Decimal("0.001")).to_integral_value(rounding=ROUND_CEILING))

r=Replay(100000)
assert r.receive(event(1,NS,((99,4),(98,6)),((101,5),(103,4))))
a=r.submit("buy",6);b=r.submit("buy",5)
assert r.receive(event(2,2*NS,(),((101,3),(103,4)),"delta"))
# Independently enumerate orders by arrival/ID, levels by price priority, and cash flow.
expected=[("buy",101,3),("buy",103,3),("buy",103,1)]
actual=[(o.side,f["price_ticks"],f["lots"]) for o in (a,b) for f in o.fills]
assert actual==expected
assert (a.filled,b.filled,a.status,b.status)==(6,1,"filled","partial")
r.advance(3*NS)
c=r.submit("sell",7);r.advance(4*NS)
expected += [("sell",99,4),("sell",98,3)]
actual += [(c.side,f["price_ticks"],f["lots"]) for f in c.fills]
assert actual==expected
cash=100000;held=fees=0
for side,p,q in expected:
    n=p*q;f=fee(n);fees+=f
    cash+= -n-f if side=="buy" else n-f
    held+=q if side=="buy" else -q
assert (r.cash,r.held,r.total_fees)==(cash,held,fees)
assert c.status=="filled";assert r.terminal()["residual_lots"]==0
print("PASS: independent Decimal-fee reference matches all 5 fills, partial counts, cash, inventory and fees.")
