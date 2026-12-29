import sys; sys.path.insert(0,'code'); import numpy as np, polars as pl, pickle, glob, zipfile, gzip, datetime as dt, json
import c7_run as R
from c8_ranksrc import big
S='/home/claude/sec/'; n,m=R.n,R.m; day=R.day
f=pl.read_parquet(S+'fin.parquet').sort('cik','period','filed').unique(['cik','period','form'],keep='first').sort('cik','period'); T=pickle.load(open(S+'tags.pkl','rb')); g={}
for r in f.iter_rows(named=True): g.setdefault(r['cik'],[]).append(r)
X={k:[] for k in range(1,12)}; cf={a:(c,x) for a,c,x in pl.read_parquet(S+'cashdiv.parquet').filter((pl.col('form')=='10-K')&pl.col('cfo').is_not_null()).select('adsh','cik','cfo').iter_rows()}
for c,L in g.items():
    for i,r in enumerate(L):
        y=next((x for x in L[max(0,i-6):i] if 355<=(r['period']-x['period']).days<=375 and x['form']==r['form'] and x['filed']<r['filed']),None); d=r['filed']; A=r['assets']
        if A and A>0:
            if r['ni'] is not None and r['nip'] is not None: X[1].append((c,d,(r['ni']-r['nip'])/A))
            if r['adsh'] in cf and r['ni'] is not None: X[5].append((c,d,cf[r['adsh']][1]/A)); X[6].append((c,d,(cf[r['adsh']][1]-r['ni'])/A))
        if r['rev'] and r['revp'] and r['revp']>=1e6: X[2].append((c,d,r['rev']/r['revp']-1))
        if y is None: continue
        if y['assets'] and y['assets']>0 and r['dr'] is not None and y['dr'] is not None and y['dr']>=.01*y['assets']: X[3].append((c,d,(r['dr']-y['dr'])/y['assets']))
        X[7].append((c,d,-float((r['filed']-r['period']).days-(y['filed']-y['period']).days))); a,b=T.get(r['adsh']),T.get(y['adsh'])
        if a is not None and b is not None and min(len(a),len(b))>=30: k=len(np.intersect1d(a,b,assume_unique=True)); X[8].append((c,d,k/(len(a)+len(b)-k)))
X[4]=[(c,q,-x) for a,c,q,x in pickle.load(open(S+'shares.pkl','rb')) if .3<x<5]
life={1:130,2:130,3:130,4:130,5:400,6:400,7:130,8:130,11:95}; D=R.D; cache={}
def col(c,d):
    if (c,d) not in cache: cache[(c,d)]=R.tick(c,d)
    return cache[(c,d)]
F=[i for i in range(int(np.searchsorted(D,np.datetime64('2012-06-29'))),n-1,21)]; Z=np.full((12,len(F),m),np.nan,np.float32); FD=np.array([day[i] for i in F],dtype='datetime64[D]')
def place(k,rows):
    for c,d,v in sorted(rows,key=lambda x:x[1]):
        if d<dt.date(2011,1,1) or not np.isfinite(v): continue
        a=int(np.searchsorted(FD,np.datetime64(d),side='right')); 
        if a>=len(F): continue
        b=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(life[k],'D'),side='right'))
        if b<=a: continue
        j=col(c,d)
        if j is not None: Z[k,a:b,j]=v
for k in (1,2,3,4,5,6,7,8): place(k,X[k]); print(k,len(X[k]),'filled share of cells',round(float(np.isfinite(Z[k]).mean()),3),flush=True)
bu=pl.read_parquet(S+'buys.parquet').filter(pl.col('fd')>=dt.date(2012,1,1)&(~pl.col('foot')) if False else (pl.col('fd')>=dt.date(2012,1,1))&(~pl.col('foot'))); q={}
for c,d,w,v in bu.group_by('cik','fd','own').agg((pl.col('s')*pl.col('p')).sum().alias('v')).iter_rows():
    if v>=1e4: q.setdefault(c,[]).append((np.datetime64(d),w))
Z[9]=0; Z[10]=0
for c,L in q.items():
    j=None
    for a,t in enumerate(FD):
        w={o for d,o in L if t-np.timedelta64(90,'D')<=d<t}
        if w: j=col(c,day[F[a]]); 
        if w and j is not None: Z[9,a,j]=len(w)
E8=pickle.load(open(S+'events8.pkl','rb'))
for c,d in E8[38]:
    j=col(c,d); a=int(np.searchsorted(FD,np.datetime64(d),side='right')); b=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(90,'D'),side='right'))
    if j is not None: Z[10,a:b,j]=1
H={}
for p in sorted(glob.glob(S+'midas/*.zip')):
    d=pl.read_csv(big(p),infer_schema_length=0).filter(pl.col('Security')=='Stock').select(pl.col('Ticker').str.to_uppercase().str.replace_all(r'[^A-Z0-9]','').alias('k'),pl.col("HiddenVol('000)").cast(pl.Float64,strict=False).alias('h'),pl.col("TradeVolForHidden('000)").cast(pl.Float64,strict=False).alias('v')).filter(pl.col('v')>0).group_by('k').agg(pl.col('h').sum(),pl.col('v').sum(),pl.len()).filter(pl.col('len')>=40); H[int(p[-9:-5])*4+int(p[-5])-1]=dict(zip(d['k'].to_list(),(d['h']/d['v']).to_list()))
for u in sorted(H):
    if any(u-a not in H for a in range(1,5)): continue
    y,nn=divmod(u,4); e=dt.date(y+(nn==3),(3*nn+3)%12+1,1)-dt.timedelta(1); d=np.datetime64(e)+np.timedelta64(90,'D'); a=int(np.searchsorted(FD,d,side='right')); b=int(np.searchsorted(FD,d+np.timedelta64(95,'D'),side='right'))
    for k,v in H[u].items():
        if k in R.kj and all(k in H[u-x] for x in range(1,5)): Z[11,a:b,R.kj[k]]=v-np.mean([H[u-x][k] for x in range(1,5)])
P=[]
for p in sorted(glob.glob(S+'fs/*.zip')): P.append(pl.read_csv(zipfile.ZipFile(p).read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['cik','sic'],truncate_ragged_lines=True,encoding='utf8-lossy'))
s=pl.concat(P).drop_nulls().filter(pl.col('sic')!='').unique('cik',keep='last'); sic=dict(zip(s['cik'].cast(pl.Int64).to_list(),s['sic'].cast(pl.Int32).to_list())); I=np.zeros(m,np.int32); own={}
for c in R.SY:
    if c in sic:
        for _,k in R.SY[c][::20]+R.SY[c][-1:]:
            j=R.kj.get(k)
            if j is not None: I[j]=sic[c]
print('industry known',round(float((I>0).mean()),3)); [print(k,'filled',round(float(np.isfinite(Z[k]).mean()),3),'nonzero',round(float((np.nan_to_num(Z[k])!=0).mean()),4)) for k in (9,10,11)]; np.savez('/home/claude/work/dolt/sig13.npz',Z=Z,F=np.array(F),SIC=I)
