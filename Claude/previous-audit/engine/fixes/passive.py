"""Synthetic conservative single-parent post-only bid / cancel / timeout IOC.

Only one active parent, no overlapping orders or direct IOC entry. Uses v1
validated event stream and shared taker overlay. No market-data adapter.
"""
from dataclasses import dataclass
from replay import Replay, Order, integer, aggressor, digest

@dataclass
class Parent(Order):
    limit_ticks: int|None = None
    queue_ahead: int = 0
    timeout_ns: int|None = None
    rested_ns: int|None = None
    cross_ns: int|None = None
    cross_allowed: bool = True
    maker_lots: int = 0
    taker_lots: int = 0

class PassiveReplay(Replay):
    def __init__(self, cash_atoms, *, timeout_ns, maker_fee_ppm, **kwargs):
        super().__init__(cash_atoms, **kwargs)
        if not integer(timeout_ns,True) or not integer(maker_fee_ppm) or maker_fee_ppm>=1_000_000:
            raise ValueError("invalid synthetic timeout/fee")
        if self.settle:raise ValueError("delayed settlement not supported for passive orders")
        self.timeout=timeout_ns; self.maker_fee=maker_fee_ppm
    def _active(self):
        return next((o for o in self.orders if o.status in ("pending","resting","cross_pending")),None)
    def submit(self,side,qty,kind="post_only"):
        if self.closed:raise ValueError("terminal")
        o=Parent(len(self.orders)+1,str(side),qty if integer(qty) else 0,self.now,self.now+self.latency)
        self.orders.append(o)
        self._log("passive_decision",oid=o.oid,side=o.side,lots=o.requested,arrival_ns=o.arrival_ns)
        if (side!="buy" or kind!="post_only" or not integer(qty,True) or qty>self.max_order
            or not self._fresh() or self.integrity_faults or
            any(x is not o and (x.status in ("pending","resting","cross_pending")
                or (x.response_ns is not None and x.response_ns>self.now)) for x in self.orders)):
            self._finish(o,"rejected","unsupported/concurrent/invalid")
        else:
            o.limit_ticks=max(self.native["buy"])
            o.decision_price_ticks=min(self.native["sell"]);o.band_bps=self.band
        return o
    def _fault(self,reason):
        result=super()._fault(reason)
        for o in self.orders:
            if o.status in ("resting","cross_pending"): self._finish(o,"partial" if o.filled else "rejected",reason)
        return result
    def _finish(self,o,status,reason=None):
        if o.filled and status in ("rejected","unfilled","cancelled"):status="partial"
        super()._finish(o,status,reason)
    def _stop(self,o,reason):
        self._finish(o,"partial" if o.filled else "cancelled",reason)
    def cancel(self,o):
        if self.closed or o is not self._active():return False
        o.cross_allowed=False
        if o.cancel_ns is None:o.cancel_ns=self.now+self.cancel_latency
        else:o.cancel_ns=min(o.cancel_ns,self.now+self.cancel_latency)
        self._log("cancel_decision",oid=o.oid,cancel_ns=o.cancel_ns)
        return True
    def _enter(self,o):
        if (not self._fresh() or self.integrity_faults or o.limit_ticks!=max(self.native["buy"])
            or o.limit_ticks>=min(self.native["sell"])):
            self._finish(o,"rejected","post-only not at arrival best bid");return
        # Worst-case per-lot fee rounding reserve; only one active parent.
        per_lot=o.limit_ticks+(o.limit_ticks*self.maker_fee+999999)//1000000
        if self.cash<o.requested*per_lot or o.limit_ticks<self.instrument.min_notional_atoms:
            self._finish(o,"rejected","insufficient worst-case passive reserve/minimum");return
        o.status="resting";o.rested_ns=self.now;o.queue_ahead=self.native["buy"][o.limit_ticks]
        o.timeout_ns=self.now+self.timeout; o.cancel_ns=o.timeout_ns+self.cancel_latency
        self._log("resting",oid=o.oid,price=o.limit_ticks,queue_ahead=o.queue_ahead,
                  timeout_ns=o.timeout_ns,cancel_ns=o.cancel_ns)
    def _advance(self,t,inclusive=True):
        if not integer(t) or t<self.now:raise ValueError("nonmonotonic simulation time")
        while (o:=self._active()) is not None:
            if o.status=="pending": due=min(o.arrival_ns,o.cancel_ns) if o.cancel_ns is not None else o.arrival_ns
            elif o.status=="resting":due=o.cancel_ns
            else:due=min(o.cross_ns,o.cancel_ns) if o.cancel_ns is not None else o.cross_ns
            if o.status=="resting" and self.last_book is not None:
                expiry=self.last_book+self.stale+1
                if expiry<=due and (expiry<t or (expiry==t and inclusive)):
                    self.now=max(self.now,expiry);self._stop(o,"stale resting book");continue
            if due>t or (due==t and not inclusive):break
            self.now=due
            if o.status=="pending":
                if o.cancel_ns is not None and o.cancel_ns<=due:self._stop(o,"entry cancelled")
                else:self._enter(o)
            elif o.status=="resting":
                if not o.cross_allowed:self._stop(o,"manual cancel")
                elif not self._fresh() or self.integrity_faults:self._stop(o,"invalid/stale cancellation book")
                else:
                    o.status="cross_pending";o.cross_ns=self.now+self.response+self.latency;o.cancel_ns=None
                    self._log("timeout_cancel_ack_cross",oid=o.oid,cross_ns=o.cross_ns)
            elif o.cancel_ns is not None and o.cancel_ns<=due:self._stop(o,"cross cancelled")
            else:
                before=o.filled
                super()._fill(o);o.taker_lots=o.filled-before
        self.now=t
    def _book_update(self,e):
        o=self._active();old=self.native["buy"].get(o.limit_ticks,0) if o and o.status=="resting" else 0
        super()._book_update(e)
        if o and o.status=="cross_pending" and e.kind=="snapshot":
            self._stop(o,"snapshot reset during timeout cross")
        if o and o.status=="resting":
            if e.kind=="snapshot":
                self._stop(o,"snapshot reset; no inferred fills")
            elif min(self.native["sell"])<=o.limit_ticks:
                # Sellers now quote at or below our bid: a resting order there was hit first.
                if e.exchange_ns-e.uncertainty_ns<=o.rested_ns:self._stop(o,"book had moved before arrival")
                else:self._maker(o,o.requested-o.filled,e.event_id)
            elif o.limit_ticks not in self.native["buy"]:
                # Others left. Our order does not vanish with them: it is now first in line
                # until its own cancellation takes effect.
                o.queue_ahead=0
            else:
                # Unknown priority: newly visible displayed size is placed ahead of us.
                o.queue_ahead+=max(0,self.native["buy"][o.limit_ticks]-old)
    def receive(self,e):
        # Only a newly accepted native trade may advance queue. Duplicate trades
        # are idempotent even when they arrive under a later receipt timestamp.
        before=self.seq
        result=super().receive(e)
        o=self._active()
        if result and self.seq!=before and getattr(e,"kind",None)=="trade" and o and o.status=="resting":
            self._trade(o,e)
        return result
    def _trade(self,o,e):
        # Conservative receipt tie: cancellation at or before receipt wins.
        # Exchange-clock lower bound must be strictly after order arrival.
        if (self.integrity_faults or self.now>=o.cancel_ns or e.exchange_ns-e.uncertainty_ns<=o.rested_ns
            or self.last_book is None or self.now-self.last_book>self.stale):return
        if aggressor(e.venue,e.native_side)!=-1 or e.trade_price_ticks>o.limit_ticks:return
        # A sell printing BELOW our bid had to clear our price first: we were filled, at our limit.
        through=e.trade_price_ticks<o.limit_ticks
        q=o.queue_ahead+o.requested if through else e.trade_lots
        advance=min(q,o.queue_ahead);o.queue_ahead-=advance;q-=advance
        self._log("queue_trade",oid=o.oid,event_id=e.event_id,advanced=advance,queue_ahead=o.queue_ahead,excess=q)
        self._maker(o,min(q,o.requested-o.filled),e.event_id)
    def _maker(self,o,q,event_id):
        if q<=0:return
        n=q*o.limit_ticks;fee=(n*self.maker_fee+999999)//1000000
        if n+fee>self.cash:raise RuntimeError("passive reserve violated")
        self.cash-=n+fee;self.held+=q;self.net_bought+=n;self.lots_bought+=q
        self.total_fees+=fee;o.filled+=q;o.notional+=n;o.fees+=fee;o.maker_lots+=q
        row={"at":self.now,"price_ticks":o.limit_ticks,"lots":q,"notional_atoms":n,
            "fee_atoms":fee,"classification":"maker","snapshot":self.snapshot,"seq":self.seq,"trade_id":event_id}
        o.fills.append(row);self._log("fill",oid=o.oid,**row)
        if o.filled==o.requested:self._finish(o,"filled")
    def decision_view(self,window_ns):
        if self._active() is not None:raise ValueError("active parent; partial account not observable")
        return super().decision_view(window_ns)
    def terminal(self):
        for o in self.orders:
            if o.status in ("pending","resting","cross_pending"):self._stop(o,"terminal pending")
            if o.filled!=sum(f["lots"] for f in o.fills) or o.filled!=o.maker_lots+o.taker_lots or o.fees!=sum(f["fee_atoms"] for f in o.fills) or o.notional!=sum(f["notional_atoms"] for f in o.fills) or not 0<=o.filled<=o.requested:
                raise RuntimeError("parent aggregate mismatch")
        return super().terminal()
