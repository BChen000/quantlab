import sys; sys.path.insert(0,'code'); import numpy as np, polars as pl, glob, datetime as dt, json, os; from multiprocessing import Pool
import c13_engine as E; R=E.R; n,m=E.n,E.m; F=E.F.astype(int); r=E.r; SIC=E.SIC//100; lo=R.LO.astype(int); PX=R.PX; S='/home/claude/sec/'; SP=E.SP
NEED=['GrossProfit','Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax','CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold','Assets']
def build():
    x=pl.concat([pl.read_parquet(f).filter(pl.col('tag').is_in(NEED)) for f in sorted(glob.glob(S+'x16_*.parquet'))]).filter(pl.col('prev').cast(pl.String)=='0')
    p=x.with_columns((pl.col('tag')+'_'+pl.col('q').cast(pl.String)).alias('c')).pivot(on='c',index=['adsh','cik','form','period','filed'],values='v',aggregate_function='first').with_columns(pl.col('filed').cast(pl.String).str.to_date('%Y%m%d',strict=False))
    ev=[]
    for z in p.iter_rows(named=True):
        A=z.get('Assets_0'); d=z['filed']
        if not A or A<=0 or d is None: continue
        Q='4' if z['form']=='10-K' else '1'; g=z.get(f'GrossProfit_{Q}'); f=lambda ks: next((z[f'{k}_{Q}'] for k in ks if z.get(f'{k}_{Q}') is not None),None)
        if g is None:
            a,b=f(NEED[1:4]),f(NEED[4:7]); g=a-b if a is not None and b is not None else None
        if g is not None: ev.append((d,z['cik'],g*(4 if Q=='1' else 1)/A))
    Z=np.full((n,m),np.nan,np.float32); D=R.D; C={}
    for d,c,v in sorted(ev,key=lambda t:t[0]):
        if d<dt.date(2011,1,1): continue
        a=int(np.searchsorted(D,np.datetime64(d),side='right')); b=int(np.searchsorted(D,np.datetime64(d)+np.timedelta64(130,'D'),side='right'))
        if b>a:
            if (c,d) not in C: C[(c,d)]=R.tick(c,d)
            j=C[(c,d)]
            if j is not None: Z[a:b,j]=v
    return Z
def day(i):
    ok=R.univ(i)[0]; g=np.where(ok&np.isfinite(Z[i])&(SIC>0))[0]; p=np.full(m,np.nan,np.float32); s=SIC[g]
    for k in np.unique(s):
        h=g[s==k]
        if len(h)>=5: p[h]=(np.argsort(np.argsort(Z[i][h],kind='stable'))+.5)/len(h)
    return i,p
def sim(z):
    step,start,cash,N,cap=z; C=cash; H={}; T=0; cost=0; V=[]; i=int(F[0])+start; end=n-1; k=0
    while i<end:
        a=int(np.searchsorted(F,i,side='right')-1); sp=np.nan_to_num(SP[a],nan=.01); p=P[i]; tot=C+sum(H.values())
        for j in [j for j in H if not(np.isfinite(p[j]) and p[j]>=.6)]: c=H[j]*sp[j]/2; C+=H[j]-c; cost+=c/tot; T+=1; del H[j]
        cnt={}
        for j in H: cnt[SIC[j]]=cnt.get(SIC[j],0)+1
        cand=np.where(np.isfinite(p)&(p>=.8))[0]; tgt=tot/N
        for j in cand[np.argsort(-p[cand]-Z[i][cand]*1e-6,kind='stable')]:
            if len(H)>=N or C<tgt*.5: break
            if j in H or cnt.get(SIC[j],0)>=cap: continue
            q=float(PX[lo[i,j],j]); s=int(min(tgt,C)//q)
            if s<1: continue
            c=s*q*sp[j]/2
            if s*q+c>C: continue
            H[j]=s*q; C-=s*q+c; cost+=c/tot; T+=1; cnt[SIC[j]]=cnt.get(SIC[j],0)+1
        e=min(i+step,end)
        for x in range(i+1,e+1):
            for j in H: H[j]*=1+float(r[x,j])
            V.append(C+sum(H.values()))
        i=e
    V=np.array(V); y=len(V)/252; return step,N,float((V[-1]/cash)**(1/y)-1),T/y,cost/y,float((V/np.maximum.accumulate(V)-1).min())
Z=build(); P=np.full((n,m),np.nan,np.float32)
if __name__=='__main__':
    q=np.load(E.O+'sig16.npz')['Z'][4]; u=Z[F]; b=np.isfinite(q)&np.isfinite(u); print('same as the tested signal',round(float((np.abs(q[b]-u[b])<1e-4).mean()),5),'cells',int(b.sum()),'of',int(np.isfinite(q).sum()),flush=True)
    with Pool(2) as p:
        for i,v in p.imap_unordered(day,range(int(F[0]),n),chunksize=40): P[i]=v
    print('ranked stocks a day',int(np.median(np.isfinite(P[F[0]:]).sum(1))),flush=True); np.save('/home/claude/work/dolt/p21.npy',P)
    J=[(s,o,c,N,k) for c,N,k in ((1e4,40,4),(1e6,300,30)) for s in (1,5,21,63) for o in range(0,63,7)]
    with Pool(2) as p: X=p.map(sim,J,chunksize=2)
    out={}
    for N in (40,300):
        for s in (1,5,21,63):
            v=np.array([x[2:] for x in X if x[0]==s and x[1]==N]); out[f'{N}_{s}']=dict(growth=round(float(v[:,0].mean()),4),growth_sd=round(float(v[:,0].std(ddof=1)),4),trades_year=round(float(v[:,1].mean())),cost_year=round(float(v[:,2].mean()),4),before_cost=round(float((v[:,0]+v[:,2]).mean()),4),worst_fall=round(float(v[:,3].min()),3)); print(N,'stocks, every',s,'days',out[f'{N}_{s}'],flush=True)
    json.dump(out,open('results/speed_check.json','w'),indent=1)
