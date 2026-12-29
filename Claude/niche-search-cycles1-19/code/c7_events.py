import polars as pl, datetime as dt
def clusters(x,need=3,amt=1e4,win=30,cool=180):
    g={}
    for c,d,w,v in x.group_by('acc','cik','fd','own',maintain_order=True).agg((pl.col('s')*pl.col('p')).sum().alias('v')).select('cik','fd','own','v').iter_rows(): g.setdefault(c,[]).append((d,w,v))
    E=[]
    for c,L in g.items():
        L.sort(key=lambda r:r[0]); la=dt.date(1900,1,1)
        for d in sorted({r[0] for r in L}):
            if (d-la).days<cool: continue
            s={}
            for a,w,v in L:
                if d-dt.timedelta(win)<=a<=d: s[w]=s.get(w,0)+v
            if sum(v>=amt for v in s.values())>=need: E.append((c,d)); la=d
    return sorted(E)
