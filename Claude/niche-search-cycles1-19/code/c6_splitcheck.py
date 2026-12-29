import pickle, numpy as np, polars as pl
O='/home/claude/work/dolt/'; days,use,det=pickle.load(open(O+'meta.pkl','rb')); T={use[j] for _,j,*_ in det}
q=pl.scan_parquet('/home/claude/work/px_to2022.parquet').filter(pl.col('t').is_in(list(T))).select('t','d','close').collect().sort('t','d'); H={t:dict(zip(g['d'],g['close'])) for (t,),g in q.group_by('t')}
res=[]
for i,j,k,x,dv in det:
    h=H.get(use[j]); 
    if not h: res.append((k,x,dv,None)); continue
    c1,c0=h.get(days[i]),h.get(days[i-1])
    if c1 and c0: res.append((k,x,dv,c1/c0))
    else: res.append((k,x,dv,None))
v=[r for r in res if r[3]]; print('checkable',len(v),'of',len(res))
real=lambda r:abs(r[3]-1)<.35
for nm,f in (('ratio up (reverse split) k>=2',lambda r:r[0]>=2),('k=1.5 up',lambda r:r[0]==1.5),('1/1.5 down',lambda r:.6<r[0]<.7),('1/2 down',lambda r:.4<r[0]<.6),('1/3 and below',lambda r:r[0]<.4)):
    a=[r for r in v if f(r)]
    if a: print(nm,len(a),'true split',round(np.mean([real(r) for r in a]),2),'| dv ratio<3:',len([r for r in a if r[2]<3]),round(np.mean([real(r) for r in a if r[2]<3] or [0]),2),'| dv>=3:',len([r for r in a if r[2]>=3]),round(np.mean([real(r) for r in a if r[2]>=3] or [0]),2),'| not checkable',len([r for r in res if r[3] is None and f(r)]))
