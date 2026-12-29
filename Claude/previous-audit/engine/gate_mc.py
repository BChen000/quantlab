"""How the approval gate behaves. Own PCG64 circular 7-day block bootstrap, 90 days, 10,000 draws."""
import sys,time;sys.path.insert(0,"orig")
import numpy as np
import synthetic_statistical_gate as g
N,B,DR=90,7,10000
rng=np.random.Generator(np.random.PCG64(26122027));IDX=rng.integers(0,N,(DR,13))
def boot(x,margin):                       # x: (hist,90) -> lower bound, p
    c=np.concatenate([x,x[:,:B]],1).cumsum(1);c=np.concatenate([np.zeros((len(x),1)),c],1)
    b7=c[:,B:B+N]-c[:,:N];b6=c[:,B-1:B-1+N]-c[:,:N];lo=np.empty(len(x));p=lo.copy();m=x.mean(1)
    for i in range(len(x)):
        e=(b7[i][IDX[:,:12]].sum(1)+b6[i][IDX[:,12]])/N;lo[i]=np.partition(e,250)[250];p[i]=(1+(e-m[i]>=m[i]-margin).sum())/(DR+1)
    return lo,p
x=np.random.default_rng(5).normal(1.8,2,N);r=g.block_bound(list(map(float,x)),1.);l,p=boot(x[None],1.)
print("cross-check vs helper (different generator): lower %.4f vs %.4f, p %.5f vs %.5f"%(r["lower"],l[0],r["p"],p[0]))
H=4000;R=np.random.default_rng(7)
def ar(phi):
    e=R.standard_normal((H,N+50));x=np.zeros_like(e)
    for t in range(1,N+50):x[:,t]=phi*x[:,t-1]+e[:,t]
    return x[:,50:]*np.sqrt(1-phi**2)
def vol():
    e=R.standard_normal((H,N+50));h=np.zeros_like(e)
    for t in range(1,N+50):h[:,t]=.8*h[:,t-1]+.6*R.standard_normal(H)
    return (e*np.exp(.5*h))[:,50:]
rare=lambda:np.where(R.random((H,N))<.05,R.exponential(20,(H,N))-0,0.)   # a rule that trades on ~5% of days
S={"independent normal days":R.standard_normal((H,N)),"day-to-day correlation 0.3":ar(.3),"day-to-day correlation 0.55 (Dot's own JS noise)":ar(.55),"heavy tails (t, 3 df)":R.standard_t(3,(H,N)),"volatility clustering":vol(),"rare winners: most days zero":rare()-1.0}
print(f"false approvals when the true edge equals the margin exactly; nominal 2.5%; {H} histories")
for k,v in S.items():
    lo,p=boot(v,0.);print(f"  {k:50} lower bound clears {100*(lo>0).mean():4.1f}%   both tests {100*((lo>0)&(p<=.025)).mean():4.1f}%")
print("effect needed for 80% approval (daily mean, in units of daily SD), independent days")
b=R.standard_normal((H//2,N))
for d in (.2,.25,.3,.35,.4):
    lo,p=boot(b+d,0.);print("  ",d,"-> approved",round(100*((lo>0)&(p<=.025)).mean(),1),"%")
print("chance that one unresolved exit voids the whole 90-day study")
for q in (1e-5,1e-4,1e-3,.02):print(f"   per-trade failure {q:.3%}: QH 8,640 trades -> {100*(1-(1-q)**8640):.1f}% void")
print("Dot's actual QH unresolved rate on Kraken 111/1079 entered = %.1f%%, Binance.US 169/242 = %.1f%%"%(100*111/1079,100*169/242))
f=lambda fee,c:((1+c)*(1+fee)/((1-c)*(1-fee))-1)*1e4
print("break-even table re-derived:",[round(f(a/1e4,2/1e4),2) for a in (80,38,25,10)],"maker40/taker80:",round(((1.004)*1/((1-.0002)*(1-.008))-1)*1e4,2),"| 2.5bp:",round(f(2.5e-4,2e-4),2),"2bp no concession",round(f(2e-4,0),2))
