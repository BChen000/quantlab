"""Offline synthetic BTC/USD spot replay. No adapters, I/O, network or strategy."""
from dataclasses import asdict, dataclass, field
import hashlib, json

NS = 1_000_000_000

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def integer(x, positive=False):
    return type(x) is int and (x>0 if positive else x>=0)

def aggressor(venue, native):
    if native not in ("buy","sell") or venue not in ("coinbase","kraken"):
        raise ValueError("unknown venue/side convention")
    return ({"buy":-1,"sell":1} if venue=="coinbase" else {"buy":1,"sell":-1})[native]

def imbalance(signed, total):
    if not integer(total) or abs(signed)>total: raise ValueError("invalid volume")
    return None if total==0 else signed/total

@dataclass(frozen=True)
class Instrument:
    venue: str = "coinbase"
    market: str = "BTC-USD"
    base: str = "BTC"
    quote: str = "USD"
    kind: str = "spot"
    scale: str = "synthetic-v1"
    # $1 per BTC tick, .001 BTC lot, .001 USD quote atom.
    tick_lot_atoms: int = 1
    fee_ppm: int = 1000
    min_notional_atoms: int = 1
    def validate(self):
        if (self.venue,self.market,self.base,self.quote,self.kind,self.scale)!=("coinbase","BTC-USD","BTC","USD","spot","synthetic-v1"):
            raise ValueError("only frozen synthetic Coinbase BTC/USD spot instrument")
        if type(self.tick_lot_atoms) is not int or self.tick_lot_atoms!=1 or not integer(self.fee_ppm) or self.fee_ppm>=1_000_000 or not integer(self.min_notional_atoms,True):
            raise ValueError("wrong unit scale or fee")

@dataclass(frozen=True)
class Event:
    event_id: str
    seq: int
    prev: int
    exchange_ns: int
    receipt_ns: int
    mono_ns: int
    uncertainty_ns: int
    kind: str
    bids: tuple = ()
    asks: tuple = ()
    native_side: str|None = None
    trade_lots: int = 0
    trade_price_ticks: int = 0
    venue: str = "coinbase"
    market: str = "BTC-USD"
    scale: str = "synthetic-v1"
    raw_hash: str = ""
    def native(self):
        d=asdict(self)
        for k in ("receipt_ns","mono_ns","uncertainty_ns","raw_hash"):d.pop(k)
        return d
    def pinned(self):
        from dataclasses import replace
        return replace(self,raw_hash=digest(self.native()))

@dataclass
class Order:
    oid: int
    side: str
    requested: int
    decided_ns: int
    arrival_ns: int
    status: str = "pending"
    filled: int = 0
    fees: int = 0
    notional: int = 0
    response_ns: int|None = None
    cancel_ns: int|None = None
    fills: list = field(default_factory=list)
    reason: str|None = None
    decision_price_ticks: int|None = None
    band_bps: int|None = None

class Replay:
    def __init__(self, cash_atoms, *, instrument=Instrument(), latency_ns=NS, response_ns=NS,
                 cancel_latency_ns=NS, stale_ns=5*NS, max_uncertainty_ns=100_000,
                 max_order_lots=1000, max_level_ppm=1_000_000, decision_band_bps=500,
                 settle_ns=0, single_position=False):
        instrument.validate()
        if not all(integer(x,True) for x in (cash_atoms,latency_ns,response_ns,cancel_latency_ns,stale_ns,max_order_lots)) or not integer(max_uncertainty_ns) or not integer(max_level_ppm,True) or max_level_ppm>1_000_000 or not integer(decision_band_bps) or decision_band_bps>=10_000:
            raise ValueError("invalid clock, policy or account")
        if not integer(settle_ns) or type(single_position) is not bool:raise ValueError("invalid settlement policy")
        # settle_ns: longest feed delay. An order arriving at the venue at T is matched only
        # once every venue event up to T can have been received. Results stay hidden until then.
        self.settle=settle_ns; self.single_position=single_position; response_ns=max(response_ns,settle_ns)
        self.matched_until=-1; self.late_matches=0; self.fault_times=[]; self.last_response=-1; self.live=[]
        self.instrument=instrument; self.initial=cash_atoms; self.cash=cash_atoms; self.held=0
        self.latency=latency_ns; self.response=response_ns; self.cancel_latency=cancel_latency_ns
        self.stale=stale_ns; self.uncertainty=max_uncertainty_ns; self.max_order=max_order_lots; self.level_ppm=max_level_ppm; self.band=decision_band_bps
        self.now=0; self.last_receipt=-1; self.last_mono=-1; self.last_exchange=-1
        self.seq=None; self.valid=False; self.last_book=None; self.snapshot=None; self.seen={}; self.coverage_start=None; self.needs_book_update=False
        self.native={"buy":{},"sell":{}}; self.available={"buy":{},"sell":{}}
        self.orders=[]; self.audit=[]; self.flow=[]; self.closed=False
        self.net_bought=0; self.net_sold=0; self.total_fees=0; self.lots_bought=0; self.lots_sold=0; self.integrity_faults=0
    def _log(self,kind,**fields):
        payload={"kind":kind,"time_ns":self.now,**fields,"previous":self.audit[-1]["hash"] if self.audit else "0"*64}
        self.audit.append({**payload,"hash":digest(payload)})
    def _finish(self,o,status,reason=None):
        o.status=status;o.reason=reason;o.response_ns=self.now+self.response;self.last_response=max(self.last_response,o.response_ns)
        self._log("order_result",oid=o.oid,status=status,reason=reason,filled=o.filled,unfilled=o.requested-o.filled,response_ns=o.response_ns)
    def _fault(self,reason):
        self.valid=False
        self.coverage_start=None;self.flow=[];self.needs_book_update=True
        self.integrity_faults+=1;self.fault_times.append(self.now)
        self._log("feed_fault",reason=reason)
        for o in self.orders:
            if o.status=="pending":self._finish(o,"rejected",reason)
        return False
    def _levels(self,rows,allow_zero):
        if type(rows)!=tuple:raise ValueError("book rows must tuple")
        result={}
        for row in rows:
            if type(row)!=tuple or len(row)!=2:raise ValueError("wrong level")
            p,q=row
            if not integer(p,True) or not integer(q) or (not allow_zero and q==0) or p in result:
                raise ValueError("invalid tick/lot/duplicate price")
            result[p]=q
        return result
    def _book_update(self,e):
        snap=e.kind=="snapshot"
        if not snap and not self.valid:raise ValueError("delta without valid snapshot")
        updates={"buy":self._levels(e.bids,not snap),"sell":self._levels(e.asks,not snap)}
        if not snap and not any(updates.values()):raise ValueError("empty book delta")
        old=self.native; avail=self.available
        n={s:({} if snap else old[s].copy()) for s in old}
        a={s:({} if snap else avail[s].copy()) for s in old}
        for side,levels in updates.items():
            for p,q in levels.items():
                if q==0:
                    n[side].pop(p,None);a[side].pop(p,None);continue
                n[side][p]=q
                prior=old[side].get(p,0); remaining=avail[side].get(p,0)
                # No automatic replenishment from repeated absolute snapshots/deltas.
                cap=q*self.level_ppm//1_000_000
                prior_cap=prior*self.level_ppm//1_000_000
                a[side][p]=max(0,min(cap,remaining+cap-prior_cap))
        if not n["buy"] or not n["sell"] or max(n["buy"])>=min(n["sell"]):
            raise ValueError("empty/crossed book")
        self.native=n;self.available=a;self.last_book=e.exchange_ns-e.uncertainty_ns
        if snap:
            self.snapshot=e.event_id;self.coverage_start=self.now;self.flow=[]
        self.valid=True;self.needs_book_update=False
    def receive(self,e):
        if self.closed:raise ValueError("terminal")
        if not isinstance(e,Event):return self._fault("unknown event")
        if not integer(e.receipt_ns) or not integer(e.mono_ns) or e.receipt_ns<self.now or e.receipt_ns<self.last_receipt or e.mono_ns<self.last_mono:
            return self._fault("nonmonotonic receipt")
        # A simultaneous arrival gets this already received book, never a future event.
        self._advance(e.receipt_ns, inclusive=False)
        # Orders that reached the venue strictly before this event match the older book.
        if self.settle and integer(e.exchange_ns) and integer(e.uncertainty_ns):self._match(e.exchange_ns-e.uncertainty_ns-1)
        self.now=e.receipt_ns;self.last_receipt=e.receipt_ns;self.last_mono=e.mono_ns
        try:
            if (e.venue,e.market,e.scale)!=(self.instrument.venue,self.instrument.market,self.instrument.scale):
                raise ValueError("instrument/venue/units mismatch")
            if not e.event_id or not integer(e.seq) or not integer(e.prev) or not integer(e.exchange_ns) or not integer(e.uncertainty_ns) or e.uncertainty_ns>self.uncertainty:
                raise ValueError("unknown event clock/sequence")
            if e.exchange_ns>e.receipt_ns-e.uncertainty_ns:
                raise ValueError("future or out-of-order exchange event")
            # A replayed old ID may use a fresh receipt; exact native payload is idempotent.
            if e.raw_hash!=digest(e.native()):raise ValueError("raw hash mismatch")
            if e.event_id in self.seen:
                if self.seen[e.event_id]!=e.raw_hash:raise ValueError("conflicting duplicate")
                self._log("duplicate",event_id=e.event_id)
                self._advance(self.now)
                return self.valid
            if e.exchange_ns<self.last_exchange:raise ValueError("out-of-order exchange event")
            if e.kind=="snapshot":
                if self.seq is not None and e.seq<=self.seq:raise ValueError("stale snapshot")
            elif self.seq is None or e.prev!=self.seq or e.seq!=self.seq+1 or not self.valid:
                raise ValueError("sequence gap or invalid book")
            if e.kind not in ("snapshot","delta","trade","heartbeat"):raise ValueError("unsupported event")
            if e.kind!="heartbeat" and e.exchange_ns-e.uncertainty_ns<=self.matched_until:
                self.late_matches+=1;raise ValueError("venue event predates an already matched order")
            if e.kind=="heartbeat":
                # Feed is alive and in sequence: an unchanged best quote is still the best quote.
                if e.bids or e.asks or e.native_side is not None or e.trade_lots or e.trade_price_ticks:raise ValueError("mixed event")
                self.last_book=e.exchange_ns-e.uncertainty_ns
            elif e.kind in ("snapshot","delta"):
                if e.native_side is not None or e.trade_lots or e.trade_price_ticks:raise ValueError("mixed event")
                self._book_update(e)
            else:
                if e.bids or e.asks or not integer(e.trade_lots,True) or not integer(e.trade_price_ticks,True):
                    raise ValueError("invalid trade")
                self.flow.append((self.now,aggressor(e.venue,e.native_side)*e.trade_lots,e.trade_lots))
                self.needs_book_update=True
            self.seen[e.event_id]=e.raw_hash;self.seq=e.seq;self.last_exchange=e.exchange_ns
            self._log("event",event_id=e.event_id,seq=e.seq,snapshot=self.snapshot,raw_hash=e.raw_hash)
        except (ValueError,TypeError) as exc:
            self._fault(str(exc));return False
        self._advance(self.now)
        return True
    def _fresh(self):
        return self.valid and not self.needs_book_update and self.last_book is not None and self.now-self.last_book<=self.stale
    def decision_view(self,window_ns):
        if self.closed or not self._fresh() or not integer(window_ns,True):
            raise ValueError("invalid/stale decision state")
        if self.coverage_start is None or self.now-window_ns<self.coverage_start:
            raise ValueError("feature window predates verified snapshot coverage")
        if self.last_response>self.now or any(o.arrival_ns<=self.now for o in self.live):
            raise ValueError("response not yet observable")
        flows=[(s,q) for t,s,q in self.flow if self.now-window_ns<=t<self.now]
        signed=sum(s for s,q in flows);total=sum(q for s,q in flows)
        return {"at":self.now,"snapshot":self.snapshot,"seq":self.seq,"signed_lots":signed,"total_lots":total,
                "imbalance":imbalance(signed,total),"bid":max(self.native["buy"]),"ask":min(self.native["sell"]),
                "cash_atoms":self.cash,"held_lots":self.held}
    def submit(self,side,qty,kind="market"):
        if self.closed:raise ValueError("terminal")
        safe_qty=qty if integer(qty) else 0
        o=Order(len(self.orders)+1,side if isinstance(side,str) else "invalid",safe_qty,self.now,self.now+self.latency)
        if self._fresh() and side in ("buy","sell"):
            o.decision_price_ticks=min(self.native["sell"]) if side=="buy" else max(self.native["buy"])
            o.band_bps=self.band
        busy=self.single_position and (bool(self.live) or (side=="buy" and self.held>0))
        prior_response=self.last_response
        self.orders.append(o);self.live.append(o)
        self._log("decision",oid=o.oid,side=o.side,lots=safe_qty,arrival_ns=o.arrival_ns,decision_price_ticks=o.decision_price_ticks,band_bps=o.band_bps,level_cap_ppm=self.level_ppm)
        if side not in ("buy","sell") or not integer(qty,True) or qty>self.max_order:
            self._finish(o,"rejected","invalid side/size")
        elif kind!="market":
            self._finish(o,"rejected","passive/limit unsupported; no touch fill")
        elif not self._fresh():
            self._finish(o,"rejected","invalid/stale decision book")
        elif busy:self._finish(o,"rejected","position or order still open")
        elif prior_response>self.now:
            self._finish(o,"rejected","prior execution response not observable")
        if o.status!="pending":self.live.remove(o)
        return o
    def cancel(self,o):
        if self.closed or o not in self.orders or o.status!="pending":return False
        if o.cancel_ns is None:o.cancel_ns=self.now+self.cancel_latency
        self._log("cancel_decision",oid=o.oid,cancel_ns=o.cancel_ns);return True
    def _fee(self,notional):
        return (notional*self.instrument.fee_ppm+999999)//1000000
    def _fill(self,o):
        if not self._fresh():self._finish(o,"rejected","invalid/stale arrival book");return
        side="sell" if o.side=="buy" else "buy"
        book=self.available[side]
        for p in sorted(book,reverse=o.side=="sell"):
            if o.decision_price_ticks is None or o.band_bps is None:raise RuntimeError("missing frozen decision band")
            if (o.side=="buy" and p*10_000>o.decision_price_ticks*(10_000+o.band_bps)) or (o.side=="sell" and p*10_000<o.decision_price_ticks*(10_000-o.band_bps)):
                break
            left=o.requested-o.filled
            if left<=0:break
            q=min(left,book[p])
            if o.side=="sell":q=min(q,self.held)
            else:
                lo,hi=0,q
                while lo<hi:
                    m=(lo+hi+1)//2;n=p*m*self.instrument.tick_lot_atoms
                    if n+self._fee(n)<=self.cash:lo=m
                    else:hi=m-1
                q=lo
            n=p*q*self.instrument.tick_lot_atoms
            if not q or n<self.instrument.min_notional_atoms:continue
            fee=self._fee(n)
            book[p]-=q
            if o.side=="buy":
                self.cash-=n+fee;self.held+=q;self.net_bought+=n;self.lots_bought+=q
            else:
                self.cash+=n-fee;self.held-=q;self.net_sold+=n;self.lots_sold+=q
            self.total_fees+=fee;o.filled+=q;o.notional+=n;o.fees+=fee
            row={"at":self.now,"price_ticks":p,"lots":q,"notional_atoms":n,"fee_atoms":fee,"classification":"taker","snapshot":self.snapshot,"seq":self.seq}
            o.fills.append(row);self._log("fill",oid=o.oid,**row)
        self._finish(o,"filled" if o.filled==o.requested else "partial" if o.filled else "unfilled")
    def _advance(self,t,inclusive=True):
        if not integer(t) or t<self.now:raise ValueError("nonmonotonic simulation time")
        self._match(t-self.settle,inclusive)
        self.now=t
    def _match(self,t,inclusive=True):
        clock=self.now
        while True:
            due=[];self.live=[o for o in self.live if o.status=="pending"]
            for o in self.live:
                if o.status!="pending":continue
                c=o.cancel_ns
                # Same-time cancellation wins (conservative assumption, explicitly frozen).
                due.append((min(o.arrival_ns,c) if c is not None else o.arrival_ns, o.oid,o))
            if not due:break
            due_at,_,o=min(due,key=lambda x:(x[0],x[1]))
            if due_at>t or (due_at==t and not inclusive):break
            self.now=due_at
            if o.cancel_ns is not None and o.cancel_ns<=o.arrival_ns:self._finish(o,"cancelled","cancel arrived before or at entry")
            else:self._fill(o);self.matched_until=max(self.matched_until,due_at)
        self.live=[o for o in self.live if o.status=="pending"];self.now=clock
    def advance(self,t):
        if self.closed:raise ValueError("terminal")
        self._advance(t)
    def terminal(self):
        if self.closed:raise ValueError("terminal already recorded")
        for o in self.orders:
            if o.status=="pending":self._finish(o,"cancelled","terminal pending")
        self.closed=True
        # No phantom liquidation: residual marks are indicative, never fills.
        bid=max(self.native["buy"]) if self._fresh() else None
        marked=self.cash+self.held*bid*self.instrument.tick_lot_atoms if bid is not None else None
        if self.cash!=self.initial-self.net_bought+self.net_sold-self.total_fees or self.held!=self.lots_bought-self.lots_sold or self.cash<0 or self.held<0:
            raise RuntimeError("account reconciliation failed")
        report={"attempts":len(self.orders),"filled":sum(o.status=="filled" for o in self.orders),
                "partial":sum(o.status=="partial" for o in self.orders),
                "cash_atoms":self.cash,"residual_lots":self.held,"indicative_mark_atoms":marked,
                "mark_kind":"bid indicative, not liquidation" if bid is not None else "missing/stale",
                "fees_atoms":self.total_fees,"integrity_faults":self.integrity_faults,"integrity_ok":self.integrity_faults==0,"fault_times_ns":list(self.fault_times),"late_matches":self.late_matches,
                "scope":"synthetic-only; no empirical grade or profitability claim","orders":[asdict(o) for o in self.orders]}
        self._log("terminal",attempts=report["attempts"],residual_lots=self.held,cash_atoms=self.cash)
        report["head"]=self.audit[-1]["hash"]
        return report
