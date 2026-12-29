import zipfile, polars as pl, numpy as np, json, sys; sys.path.insert(0,'code')
import c7_run as R
z=zipfile.ZipFile('/home/claude/sec/spreads2013.zip'); P=[]
for i in [x for x in z.infolist() if x.filename.endswith('.csv')]: 
    d=pl.read_csv(z.read(i),infer_schema_length=0).select(pl.col('Ticker').str.replace_all(r'[^A-Z0-9]','').alias('k'),pl.col('TWRQSpread').str.strip_chars().cast(pl.Float64,strict=False).alias('q'),pl.col('VWRESpread').str.strip_chars().cast(pl.Float64,strict=False).alias('e')); P.append(d.with_columns(pl.lit(i.filename[:6]).alias('mo')))
x=pl.concat(P).filter((pl.col('q')>0)&(pl.col('q')<.5)).group_by('k','mo').agg(pl.col('q').median(),pl.col('e').median(),pl.len()).filter(pl.col('len')>=10); Y=[];E=[]
for k,mo,q,e,_ in x.sort('mo','k').iter_rows():
    j=R.kj.get(k)
    if j is None: continue
    i=int(np.searchsorted(R.D,np.datetime64(f'{mo[:4]}-{mo[4:]}-15'))); ok,lv,m,c=R.univ(i)
    if ok[j]: Y.append((np.log(q),np.log(c[j]),lv[j],np.log(R.vol(i,j)))); E.append(e)
Y=np.array(Y); M=np.c_[np.ones(len(Y)),Y[:,1:]]; b,*_=np.linalg.lstsq(M,Y[:,0],rcond=None); f=M@b; res=Y[:,0]-f; r2=1-res.var()/Y[:,0].var(); sm=np.log(np.exp(res).mean()); b2=b.copy(); b2[0]+=sm; b75=b.copy(); b75[0]+=np.percentile(res,75); E=np.array(E)
print('stock-months',len(Y),'R2',round(r2,3),'coef',b.round(3),'median quoted',round(float(np.exp(np.median(Y[:,0]))),4),'mean quoted',round(float(np.exp(Y[:,0]).mean()),4),'mean model',round(float(np.exp(M@b2).mean()),4),'mean effective',round(float(np.nanmean(E)),4))
lv=Y[:,2]/np.log(10)
for a,c in ((5.3,6),(6,6.5),(6.5,7),(7,7.31)): w=(lv>=a)&(lv<c); print(f'dollar volume 10^{a}-{c}: quoted spread median {np.exp(np.median(Y[w,0])):.4f} mean {np.exp(Y[w,0]).mean():.4f} n {w.sum()}')
json.dump(dict(b=b2.tolist(),b75=b75.tolist(),r2=float(r2),n=len(Y),mean_quoted=float(np.exp(Y[:,0]).mean()),mean_effective=float(np.nanmean(E))),open('results/cycle7_spread_model.json','w'),indent=1)
