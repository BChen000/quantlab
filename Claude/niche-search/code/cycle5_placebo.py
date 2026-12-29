import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, csv, datetime as dt, warnings; warnings.filterwarnings('ignore')
from cycle5 import matrices, load, nw
days,ts,ti,O,A,C,V=matrices(); D=np.array(days,dtype='datetime64[D]'); rng=np.random.default_rng(8)
R='/home/claude/work/ind/'; low=set()
for x in open(R+'data/insider_I1_under2.txt').read().strip().split(';'):
    p=x.split(',')
    for v in p[1:]: low.add((p[0],str(dt.date(1970,1,1)+dt.timedelta(int(v)+13000))))
rows=[r for r in csv.DictReader(open(R+'results/cycle5_rows.csv')) if r['family']=='I1' and r['matched63'] and (r['ticker'],r['filed']) not in low]
ev={}
for f in ('I1','I2'):
    for t,ds in load(f'data/insider_{f}.txt'):
        if t in ti: ev.setdefault(ti[t],[]).extend(np.datetime64(d) for d in ds)
def month(m,x):
    g={}
    for a,b in zip(m,x):
        if np.isfinite(b): g.setdefault(a,[]).append(b)
    o=[];h=[]
    for a in sorted(g):
        h+=g[a]
        if len(h)>=3: o.append(np.mean(h)); h=[]
    return round(float(np.mean(o)),4),round(float(nw(o)),2)
XS=[];P=[];real=[];late=[];mon=[];worst=[];n200=[]
cache={}
for r in rows:
    i=days.index(dt.date.fromisoformat(r['entry'])); j=ti[r['ticker']]
    if i not in cache:
        lo=i-60; v=np.nanmedian(V[lo:i],axis=0); c=C[i-1]; m=A[i-1]/A[i-127]-1; ok=(c>=2)&(v>=2e5)&(v<=2e7)&(np.isfinite(V[lo:i]).sum(0)>=50)&np.isfinite(m)&(m<10)&np.isfinite(O[i])
        for jj,z in ev.items():
            if ok[jj] and any(D[i]-np.timedelta64(180,'D')<=y<D[i] for y in z): ok[jj]=False
        cache[i]=(ok,np.log(np.where(v>0,v,np.nan)),m)
    ok,lv,m=cache[i]; lvj=np.log(float(r['dollar_volume'])); mj=float(r['momentum126']); w=np.where(ok)[0]; w=w[w!=j]
    d=((lv[w]-lvj)/lv[w].std())**2+((m[w]-mj)/m[w].std())**2; c=w[np.argsort(d)[:21]]; x=O[i+63,c]/O[i,c]-1
    XS.append(x); k=rng.integers(0,21); P.append(x[k]-np.nanmean(np.delete(x,k))); real.append(O[i+63,j]/O[i,j]-1-np.nanmean(x[:20])); mon.append(r['entry'][:7])
    if i+68<len(days): late.append(O[i+68,j]/O[i+5,j]-1-np.nanmean(O[i+68,c]/O[i+5,c]-1))
    else: late.append(np.nan)
print('events',len(rows)); print('real recomputed',month(mon,real)); print('placebo',month(mon,P)); print('buy 5 days later',month(mon,late))

XS=np.array(XS); real=np.array(real); mon=np.array(mon); S=np.nansum(XS,1); N=np.isfinite(XS).sum(1); um=sorted(set(mon)); g=[];h=[]
for a in um:
    h+=list(np.where(mon==a)[0])
    if len(h)>=3: g.append(np.array(h)); h=[]
def stat(v): return float(np.mean([np.nanmean(v[q]) for q in g]))
T=stat(real); null=[]; nullt=[]
for _ in range(2000):
    k=rng.integers(0,21,len(XS)); xk=XS[np.arange(len(XS)),k]; v=xk-(S-xk)/(N-1); m=np.array([np.nanmean(v[q]) for q in g]); null.append(m.mean()); nullt.append(nw(m))
null=np.array(null); nullt=np.array(nullt); m=np.array([np.nanmean(real[q]) for q in g])
print('real',round(T,4),'null mean',round(null.mean(),4),'null sd',round(null.std(),4),'empirical p',(1+(null>=T).sum())/2001,'max null',round(null.max(),4))
print('t real',round(nw(m),2),'null t 95/99 pct',np.round(np.percentile(nullt,[95,99]),2),'p by t',(1+(nullt>=nw(m)).sum())/2001)
import json; json.dump(dict(real=T,null_mean=float(null.mean()),null_sd=float(null.std()),p=float((1+(null>=T).sum())/2001),delayed_5_days=month(mon,late)),open(R+'results/cycle5_placebo.json','w'))
