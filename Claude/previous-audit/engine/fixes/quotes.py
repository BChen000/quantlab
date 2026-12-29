"""Quote handling for CHANGE-ONLY best-quote files (Tardis 'quotes'). Offline helpers.

A row is written only when the best quote changes. No new row means the quote still stands,
so 'older than 1 s' is not evidence of missing data. What does matter is feed silence:
use a gap limit and, where available, other-channel activity.
"""
import numpy as np
US=1_000_000
def asof(receipt,exchange,t,max_silence=60*US):
    """Index of the best quote known at t, or None. Last row of a tied receipt group is the state."""
    i=int(np.searchsorted(receipt,t,"left"))-1
    if i<0 or t-receipt[i]>max_silence or exchange[i]>=t:return None
    return i
def exit_index(receipt,exchange,t,deadline,ready,max_silence=60*US):
    """First moment >= t at which the exit can execute. Never drops the position silently.
    ready(i)->bool says whether quote i is executable. Returns (index,time) or (None,deadline)."""
    i=asof(receipt,exchange,t,max_silence)
    if i is not None and ready(i):return i,t
    j=int(np.searchsorted(receipt,t,"left"))
    while j<len(receipt) and receipt[j]<=deadline:
        if ready(j):return j,int(receipt[j])
        j+=1
    return None,deadline
def bar_closes(receipt,mid,edges,max_silence=60*US):
    """Bar close from the prevailing mid, so a bar without trades does not erase a day of signals."""
    out=np.full(len(edges),np.nan)
    for k,t in enumerate(edges):
        i=int(np.searchsorted(receipt,t,"left"))-1
        if i>=0 and t-receipt[i]<=max_silence:out[k]=mid[i]
    return out
def tied_group_price(prices,buying):
    """Several trades in one packet: use the price worst for us, do not delete the packet."""
    p=np.asarray(prices,float)
    if not len(p) or not np.isfinite(p).all():raise ValueError("prices")
    return float(p.max() if buying else p.min())
