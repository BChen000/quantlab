import sys; sys.path.insert(0,'code'); import numpy as np, json, gzip, glob, datetime as dt, c7_run as R
q=np.load(R.O+'sig13.npz'); F=q['F'].astype(int); SIC=q['SIC']; X=np.load(R.O+'eng13.npz')['X']; LV=np.load(R.O+'eng13.npz')['LV']; n,m=R.n,R.m; D=R.D; ev={}; seen=0; miss=0; days=0
for f in sorted(glob.glob('/home/claude/sec/er/*.json.gz')):
    days+=1
    for ad,cs,d,pe,it,fm,_ in json.load(gzip.open(f,'rt')):
        assert d<='2022-12-31'
        if fm!='8-K' or '2.02' not in (it or []): continue
        dd=dt.date.fromisoformat(d)
        for c in cs:
            seen+=1; j=R.tick(c,dd)
            if j is None: miss+=1; continue
            ev.setdefault(j,set()).add(dd)
Z=np.full((75,len(F),m),np.nan,np.float32); E={}
for j,s in ev.items():
    L=[]
    for d in sorted(s):
        if L and (d-L[-1][0]).days<=20: continue
        i=int(np.searchsorted(D,np.datetime64(d))); 
        if i+1>=n: continue
        w=X[i-1:i+2,j]; L.append((d,i,float(w.sum()) if np.isfinite(w).all() and i-1>=int(F[0])-5 else np.nan))
    E[j]=L
print('days',days,'release filings',seen,'without a listed stock',miss,'stocks',len(E),'releases kept',sum(map(len,E.values())),'with a reaction',sum(np.isfinite(x[2]) for L in E.values() for x in L))
g4={}; [g4.setdefault(int(s),[]).append(j) for j,s in enumerate(SIC) if s>0]; last=np.full((len(F),m),10**6); own=np.full((len(F),m),np.nan)
for j,L in E.items():
    for a,i in enumerate(F):
        k=[x for x in L if x[1]+2<=i]
        if k: d,ii,v=k[-1]; last[a,j]=(R.day[i]-d).days; own[a,j]=v
Z[72]=np.where(last<=95,own,np.nan); fr=np.where((last<=30)&np.isfinite(own),np.clip(own,-.25,.25),np.nan)
for a,i in enumerate(F):
    y=np.nansum(np.where(np.isfinite(X[i-20:i+1]),X[i-20:i+1],0),0); live=np.isfinite(X[i-20:i+1]).sum(0)>=15; lv=LV[a]
    for s,J in g4.items():
        J=np.array(J); p=fr[a,J]; c=np.isfinite(p)
        if c.sum()>=2: w=J[(last[a,J]>45)&(last[a,J]<=200)]; Z[71,a,w]=p[c].mean()
        K=J[live[J]&np.isfinite(lv[J])]
        if len(K)>=3:
            o=K[np.argsort(-lv[K])]; cs=np.cumsum(np.clip(y[o],-.5,.5)); Z[73,a,o[2:]]=cs[1:-1]/np.arange(2,len(o))
np.savez('/home/claude/work/dolt/sig20.npz',Z=Z[71:74]); OK=np.load(R.O+'eng13.npz')['OK']
for k in (71,72,73): c=(np.isfinite(Z[k])&OK).sum(1); print(k,'stocks rankable per month: median',np.median(c),'min',c.min(),'months under 200:',int((c<200).sum()),'of',len(F))
