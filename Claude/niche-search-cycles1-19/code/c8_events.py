import sys; sys.path.insert(0,'code'); import c7_run as R, polars as pl, numpy as np, pickle, gzip, glob, datetime as dt, json, zipfile
from c8_ranksrc import hidden
S='/home/claude/sec/'; E6=pickle.load(open(S+'events6.pkl','rb')); E={32:E6[2],33:E6[3],35:E6[5],36:E6[6],37:E6[7]}
acc={};sp={}
for f in sorted(glob.glob(S+'idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.rstrip('\n').split('|')
        if len(p)!=5: continue
        if p[2]=='SC 13D': acc.setdefault(p[4].split('/')[-1],[]).append((int(p[0]),dt.date.fromisoformat(p[3])))
        elif p[2]=='10-12B': c=int(p[0]); d=dt.date.fromisoformat(p[3]); sp[c]=min(d,sp.get(c,d))
a=[]
for L in acc.values():
    c=[x for x in dict.fromkeys(L) if R.tick(*x) is not None]
    if len({x[0] for x in c})==1: a.append(c[0])
E[38]=a; s=[]
for c,d in sp.items():
    b=None
    for k in dict.fromkeys(k for q,k in R.SY.get(c,[]) if 0<=(q-d).days<=500):
        j=R.kj.get(k)
        if j is None: continue
        w=np.where(R.LIVE[:,j])[0]; w=w[R.D[w]>np.datetime64(d)]
        if len(w) and w[0]>60 and not R.LIVE[w[0]-60:w[0],j].any() and (R.day[w[0]]-d).days<=365 and (b is None or w[0]<b[1]): b=(j,int(w[0]))
    if b: s.append((b[0],b[1]+21,c,R.day[min(b[1]+20,R.n-1)]))
E[34]=s
f=pl.read_parquet(S+'fin.parquet').select('adsh','ni','assets'); x=pl.read_parquet(S+'cashdiv.parquet'); k=x.filter((pl.col('form')=='10-K')&pl.col('cfo').is_not_null()).join(f,on='adsh').filter((pl.col('assets')>0)&pl.col('ni').is_not_null()).with_columns((pl.col('cfo')/pl.col('assets')).alias('r'),(pl.col('filed').dt.year()*4+pl.col('filed').dt.quarter()).alias('q')); by={q[0]:g['r'].to_numpy() for q,g in k.group_by('q')}
E[39]=[(c,d) for c,d,r,q,cf,ni in k.select('cik','filed','r','q','cfo','ni').iter_rows() if len(by.get(q-1,[]))>=100 and r>np.percentile(by[q-1],80) and cf>ni]
g={}
for c,d,v in x.select('cik','filed','dv').iter_rows(): g.setdefault(c,[]).append((d,v))
E[40]=[(c,d) for c,L in g.items() for i,(d,v) in enumerate(L) if v and (p:=[y for q,y in L[:i] if 0<(d-q).days<=730]) and len(p)>=6 and not any(p)]
E[42]=hidden(R)
pickle.dump(E,open(S+'events8.pkl','wb')); print({k:len(v) for k,v in sorted(E.items())})
