import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, csv, json, datetime as dt, warnings; warnings.filterwarnings('ignore')
from cycle5 import matrices, load, nw
from scipy.stats import norm
R='/home/claude/work/ind/'; days,ts,ti,O,A,C,V=matrices(); D=np.array(days,dtype='datetime64[D]')
ev={}
for f in ('I1','I2'):
    for t,ds in load(f'data/insider_{f}.txt'):
        if t in ti: ev.setdefault(ti[t],[]).extend(np.datetime64(d) for d in ds)
low=set()
for x in open(R+'data/insider_I1_under2.txt').read().strip().split(';'):
    p=x.split(',')
    for v in p[1:]: low.add((p[0],str(dt.date(1970,1,1)+dt.timedelta(int(v)+13000))))
sv=[dict(m=r['entry'][:7],x=float(r['matched63']),raw=float(r['raw63']),mom=float(r['momentum126'])) for r in csv.DictReader(open(R+'results/cycle5_rows.csv')) if r['family']=='I1' and r['matched63'] and (r['ticker'],r['filed']) not in low and '2020'<=r['entry'][:4]]
raw=open(R+'data/insider_I1_delisted_2020_2022.txt').read().strip().split(';'); print('rows',len(raw),'checksum',sum(int(x.split(',')[4]) for x in raw))
ds=[]; cache={}
for z in raw:
    s,d,dv,mom,ret,fl=z.split(','); d=dt.date(2000+int(d[:2]),int(d[2:4]),int(d[4:])); i=days.index(d); mj=int(mom)/1000; lvj=np.log(int(dv)*1e3)
    if i not in cache:
        lo=i-60; v=np.nanmedian(V[lo:i],axis=0); c=C[i-1]; m=A[i-1]/A[i-127]-1; ok=(c>=2)&(v>=2e5)&(v<=2e7)&(np.isfinite(V[lo:i]).sum(0)>=50)&np.isfinite(m)&(m<10)&np.isfinite(O[i])
        for jj,q in ev.items():
            if ok[jj] and any(D[i]-np.timedelta64(180,'D')<=y<D[i] for y in q): ok[jj]=False
        cache[i]=(ok,np.log(np.where(v>0,v,np.nan)),m)
    ok,lv,m=cache[i]; w=np.where(ok)[0]; k=((lv[w]-lvj)/lv[w].std())**2+((m[w]-mj)/m[w].std())**2; c=w[np.argsort(k)[:20]]
    ds.append(dict(m=str(d)[:7],x=int(ret)/1e4-float(np.nanmean(O[i+63,c]/O[i,c]-1)),raw=int(ret)/1e4,mom=mj))
def s(rows,cost=0):
    g={}
    for r in rows: g.setdefault(r['m'],[]).append(r['x']-cost)
    o=[];h=[]
    for a in sorted(g):
        h+=g[a]
        if len(h)>=3: o.append(np.mean(h)); h=[]
    t=nw(o); return dict(n=len(rows),months=len(o),by_month=round(float(np.mean(o)),4),t=round(float(t),2),p=round(float(1-norm.cdf(t)),3),by_event=round(float(np.mean([r['x']-cost for r in rows])),4),median=round(float(np.median([r['x']-cost for r in rows])),4))
res=dict(still_listed=s(sv),since_delisted=s(ds),combined=s(sv+ds),combined_net1=s(sv+ds,.01),combined_ex_spring2020=s([r for r in sv+ds if r['m'] not in ('2020-03','2020-04')]),listed_ex_spring2020=s([r for r in sv if r['m'] not in ('2020-03','2020-04')]),delisted_ex_spring2020=s([r for r in ds if r['m'] not in ('2020-03','2020-04')]))
for a,b in (('down_over_30pct',lambda r:r['mom']<-.3),('other',lambda r:r['mom']>=-.3)): res[a]=dict(listed=s([r for r in sv if b(r)]),delisted=s([r for r in ds if b(r)]),combined=s([r for r in sv+ds if b(r)]))
json.dump(res,open(R+'results/cycle5_survivor.json','w'),indent=1)
for k,v in res.items(): print(k,v)
