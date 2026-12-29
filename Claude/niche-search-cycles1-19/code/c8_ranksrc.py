import zipfile, glob, io, polars as pl, numpy as np, datetime as dt
def big(f):
    z=zipfile.ZipFile(f); i=max(z.infolist(),key=lambda x:x.file_size); b=z.read(i); return big(io.BytesIO(b)) if b[:2]==b'PK' else b
def hidden(R):
    H={}
    for f in sorted(glob.glob('/home/claude/sec/midas/*.zip')):
        d=pl.read_csv(big(f),infer_schema_length=0).filter(pl.col('Security')=='Stock').select(pl.col('Ticker').str.to_uppercase().str.replace_all(r'[^A-Z0-9]','').alias('k'),pl.col("HiddenVol('000)").cast(pl.Float64,strict=False).alias('h'),pl.col("TradeVolForHidden('000)").cast(pl.Float64,strict=False).alias('v')).filter(pl.col('v')>0).group_by('k').agg(pl.col('h').sum(),pl.col('v').sum(),pl.len()).filter(pl.col('len')>=40); q=int(f[-9:-5])*4+int(f[-5])-1; H[q]=dict(zip(d['k'].to_list(),(d['h']/d['v']).to_list()))
    E=[]
    for q in sorted(H):
        if any(q-a not in H for a in range(1,5)): continue
        X={k:v-np.mean([H[q-a][k] for a in range(1,5)]) for k,v in H[q].items() if all(k in H[q-a] for a in range(1,5))}; t=np.percentile(list(X.values()),90); y,n=divmod(q,4); e=dt.date(y+(n==3),(3*n+3)%12+1,1)-dt.timedelta(1); d=e+dt.timedelta(90)
        if d>dt.date(2022,12,30): continue
        i=int(np.searchsorted(R.D,np.datetime64(d),side='right')); E+=[(R.kj[k],i,k,d) for k,v in X.items() if v>t and k in R.kj]
    return E
