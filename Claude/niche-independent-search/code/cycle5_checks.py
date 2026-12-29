import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import csv, numpy as np, datetime as dt, json
from cycle5 import nw
from scipy.stats import norm
R='/home/claude/work/ind/'; rows=[r for r in csv.DictReader(open(R+'results/cycle5_rows.csv')) if r['family']=='I1' and r['matched63']]
F=lambda r,k:float(r[k])
def by(rs,k='matched63',cost=0.0):
    g={}
    for r in rs: g.setdefault(r['entry'][:7],[]).append(F(r,k)-cost)
    o=[];h=[]
    for m in sorted(g):
        h+=g[m]
        if len(h)>=3: o.append(np.mean(h)); h=[]
    v=np.array(o); t=nw(v); return dict(n=len(rs),months=len(v),mean=round(float(v.mean()),4),t=round(float(t),2),p=round(float(1-norm.cdf(t)),4))
print('all',by(rows)); print('net 1%',by(rows,cost=.01)); print('net 2%',by(rows,cost=.02))
x=np.array([F(r,'matched63') for r in rows]); lo,hi=np.percentile(x,[1,99])
for r in rows: r['w']=min(max(F(r,'matched63'),lo),hi)
print('winsorized 1/99',by(rows,'w')); print('trim top 1%',by([r for r in rows if F(r,'matched63')<hi]))
print('without Mar-Apr 2020',by([r for r in rows if r['entry'][:7] not in('2020-03','2020-04')]))
print('without 2008-2009',by([r for r in rows if r['entry'][:4] not in('2008','2009')]))
for a,b in ((2e5,1e6),(1e6,5e6),(5e6,2e7)): print(f'dollar volume {a:.0f}-{b:.0f}',by([r for r in rows if a<=F(r,'dollar_volume')<b]))
for a,b in ((-1,-.3),(-.3,-.1),(-.1,.1),(.1,9)): print(f'prior 6 month return {a} to {b}',by([r for r in rows if a<=F(r,'momentum126')<b]))
s=sorted(x)[::-1]; print('top 10 events',[round(z,2) for z in s[:10]],'share of total',round(sum(s[:22])/sum(x),2),'from the best 1%')
