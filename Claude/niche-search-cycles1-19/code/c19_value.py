import sys, os; sys.path.insert(0,'code'); import c16_score as S, numpy as np, polars as pl, glob, json, datetime as dt; E=S.E; R=E.R; from multiprocessing import Pool; P19=E.O+'sig19.npz'; F=E.F; m=E.m; FD=np.array([R.day[int(i)] for i in F],dtype='datetime64[D]')
if not os.path.exists(P19):
    D='/home/claude/sec/'; fin=pl.read_parquet(D+'fin.parquet').drop('shares').join(pl.read_parquet(D+'shares19.parquet'),on='adsh').select('adsh','cik','filed','ni','shares'); eq=pl.concat([pl.read_parquet(f) for f in sorted(glob.glob(D+'x16_*.parquet'))]); e=eq.filter(pl.col('tag').is_in(['StockholdersEquity','StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest'])).group_by('adsh').agg(pl.col('v').first().alias('eq')); rv=eq.filter(pl.col('tag').is_in(['Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax'])&(pl.col('prev')==0)).with_columns((pl.col('v')*pl.when(pl.col('q')==1).then(4).otherwise(1)).alias('s'),pl.when((pl.col('form')=='10-K')==(pl.col('q')==4)).then(1).otherwise(0).alias('g')).filter(pl.col('g')==1).group_by('adsh').agg(pl.col('s').max()); cf=pl.read_parquet(D+'cashdiv.parquet').filter((pl.col('form')=='10-K')&pl.col('cfo').is_not_null()).select('adsh','cfo'); x=fin.join(e,on='adsh',how='left').join(rv,on='adsh',how='left').join(cf,on='adsh',how='left').join(eq.select('adsh','form').unique('adsh'),on='adsh',how='left').sort('filed'); B=np.full((6,len(F),m),np.nan); C={}
    for a,c,d,ni,sh,q,s,o,fm in x.iter_rows():
        i=int(np.searchsorted(FD,np.datetime64(d),side='right')); u=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(130,'D'),side='right')); w=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(400,'D'),side='right'))
        if u<=i or d<dt.date(2011,1,1): continue
        j=R.tick(c,d)
        if j is None: continue
        B[0,i:u,j]=sh
        if q is not None: B[1,i:u,j]=q
        if ni is not None: B[2,i:u,j]=ni*(1 if fm=='10-K' else 4)
        if s is not None: B[4,i:u,j]=s
        if o is not None: B[3,i:w,j]=o
    px=E.E_['PXF']; mc=B[0]*px; mc[~(mc>1e6)|(mc>5e10)]=np.nan; Z=np.full((5,len(F),m),np.nan,np.float32)
    for k in range(1,5): Z[k]=B[k]/mc
    np.savez(P19,Z=Z,MC=mc)
ZC=np.load(P19)['Z']; NC={1,2,3,4}
def score(mode,perm=None):
    out=[]
    for a in range(len(F)):
        pos,M=E.CT[a]; src=pos if perm is None else perm[pos]; c=S.comp(ZC,(1,2,3,4),NC,2,a,src) if mode!='G' else None; g=S.comp(S.ZB,(4,),S.NB,1,a,src) if mode!='C' else None
        if mode=='C': s=c
        elif mode=='G': s=g; cc=S.comp(ZC,(1,2,3,4),NC,2,a,src); s=np.where(np.isfinite(cc),s,np.nan)
        elif isinstance(mode,int): s=S.comp(ZC,(mode,),NC,1,a,src)
        else: s=(g-np.nanmean(g))/np.nanstd(g)+(c-np.nanmean(c))/np.nanstd(c)
        k=np.isfinite(s)
        if k.sum()<200: out.append(None); continue
        b,*_=np.linalg.lstsq(M[k],s[k],rcond=None); e=s[k]-M[k]@b; out.append((pos[k],np.argsort(np.argsort(e))/k.sum()))
    return out
S.score=score
if __name__=='__main__':
    print('filled',[round(float(np.isfinite(ZC[k][E.OK]).mean()),2) for k in range(1,5)]); p=Pool(2); out={}
    for md in ('C','GC','G'): o,q=S.full(md,p,200); G,N,*_=E.run(q); o['late_21']=E.run(q,lag=21)[1].mean()*252; o['by_year']={str(y):N[S.YY==y].mean()*252 for y in np.unique(S.YY)}; out[md]=S.rd(o); print('\n==',md); [print('  ',k,v) for k,v in out[md].items()]; sys.stdout.flush()
    for k,nm in ((1,'book'),(2,'earnings'),(3,'cash flow'),(4,'sales')): q=score(k); G,N,*_=E.run(q); W,*_=E.run(q,side=-1); D=G-W; out[nm]=S.rd(dict(gap=D.mean()*252,z=D.mean()*252/E.nw(D),top_net=N.mean()*252,bottom=W.mean()*252)); print(nm,out[nm])
    json.dump(out,open('results/cycle19_value.json','w'),indent=1)
