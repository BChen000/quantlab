"""Strict study gate. Replaces direct use of family_decision. Offline, no I/O.

One place knows which endpoints each family must supply and what the margins are.
Outcomes: APPROVE, REJECT, REJECT_NO_TRADES, UNGRADABLE. Good data with no trades is an
answer (reject). Missing data is not. Unresolved exits are bounded, never dropped.
"""
from math import isfinite
import numpy as np
FAMILIES={"QH":{"net":1.0,"vs_shift":0.25},"A-FLOW":{"mse_reduction":0.01,"net":0.10,"vs_baseline":0.05}}
SEED,DRAWS,BLOCK=26122027,10_000,7

def _real(x):return type(x) in (int,float) and isfinite(x)
def check_endpoint(name,e):
    if not isinstance(e,dict) or set(e)!={"lower","p","unit"}:raise ValueError(f"{name}: need exactly lower, p, unit")
    if not _real(e["lower"]):raise ValueError(f"{name}: lower bound not finite")
    if not _real(e["p"]) or not 0<=e["p"]<=1:raise ValueError(f"{name}: p outside [0,1]")
    if e["unit"]!=("fraction" if name=="mse_reduction" else "bp_per_scheduled"):raise ValueError(f"{name}: wrong unit")
def holm(p):
    m=len(p);out=[0.]*m;floor=0.
    for r,i in enumerate(sorted(range(m),key=p.__getitem__)):
        floor=max(floor,min(1.,(m-r)*p[i]));out[i]=floor
    return out
def decide(studies,alpha=.05):
    """studies: {family: {endpoints, coverage, completed_trades, severe_net, unresolved_bounded}}"""
    if set(studies)!=set(FAMILIES):raise ValueError("every registered family must be reported, no others")
    ps={};status={}
    for f,s in studies.items():
        if set(s)!={"endpoints","coverage","completed_trades","severe_net","unresolved_bounded"}:raise ValueError(f"{f}: wrong study fields")
        if not _real(s["coverage"]) or not 0<=s["coverage"]<=1 or type(s["completed_trades"]) is not int or s["completed_trades"]<0 or type(s["unresolved_bounded"]) is not bool:raise ValueError(f"{f}: bad study field")
        ps[f]=1.
        if s["coverage"]<.99 or not s["unresolved_bounded"]:status[f]="UNGRADABLE";continue
        if s["completed_trades"]<30:status[f]="REJECT_NO_TRADES";continue
        if set(s["endpoints"])!=set(FAMILIES[f]):raise ValueError(f"{f}: endpoints must be exactly {sorted(FAMILIES[f])}")
        for n,e in s["endpoints"].items():check_endpoint(n,e)
        if not _real(s["severe_net"]):raise ValueError(f"{f}: severe_net not finite")
        ps[f]=max(e["p"] for e in s["endpoints"].values())
    names=list(FAMILIES);adj=dict(zip(names,holm([ps[n] for n in names])))
    for f in names:
        if f in status:continue
        s=studies[f];ok=all(s["endpoints"][n]["lower"]>m for n,m in FAMILIES[f].items()) and s["severe_net"]>0 and adj[f]<=alpha
        status[f]="APPROVE" if ok else "REJECT"
    return {f:{"status":status[f],"adjusted_p":adj[f]} for f in names}
def bound_unresolved(net,unresolved,worst_bp):
    """Charge each unresolved trade a stated worst case instead of voiding or dropping it."""
    net=np.asarray(net,float);u=np.asarray(unresolved,bool)
    if net.shape!=u.shape or not _real(float(worst_bp)) or worst_bp>=0 or not np.isfinite(net[~u]).all():raise ValueError("bad bound input")
    return np.where(u,worst_bp,net)
def joint_bootstrap(daily,margins,*,seed=SEED,draws=DRAWS,block=BLOCK):
    """daily: {endpoint: per-day array}. One set of resampled days for all endpoints (PCG64)."""
    names=list(daily);x=np.column_stack([np.asarray(daily[n],float) for n in names]);n=len(x)
    if n<2*block or not np.isfinite(x).all():raise ValueError("too few or invalid days")
    if (x.std(0)<=1e-9*np.maximum(1,np.abs(x).max(0))).any():raise ValueError("no variation: undefined")
    rng=np.random.Generator(np.random.PCG64(seed));k=-(-n//block)
    idx=((rng.integers(0,n,(draws,k,1))+np.arange(block))%n).reshape(draws,-1)[:,:n]
    est=x[idx].mean(1);obs=x.mean(0);out={}
    for j,nm in enumerate(names):
        out[nm]={"estimate":float(obs[j]),"lower":float(np.sort(est[:,j])[int(.025*draws)]),"p":float((1+(est[:,j]-obs[j]>=obs[j]-margins[nm]).sum())/(draws+1))}
    return out
