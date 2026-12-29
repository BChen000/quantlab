import polars as pl, numpy as np, pickle, gc
S='/home/claude/sec/'; O='/home/claude/work/dolt/'
n=lambda c:pl.col(c).str.to_uppercase().str.replace_all(r'[^A-Z0-9]','')
day=pl.scan_parquet(O+'ohlcv.parquet').group_by('d').len().filter(pl.col('len')>1500).sort('d').collect()['d'].to_list(); D=len(day); ix=pl.DataFrame({'d':day,'i':np.arange(D,dtype=np.int32)}).lazy()
m=pl.scan_parquet(S+'midas.parquet').with_columns(n('t').alias('k')); keys=sorted(m.select('k').unique().collect()['k'].to_list()); kx=pl.DataFrame({'k':keys,'j':np.arange(len(keys),dtype=np.int32)}).lazy(); N=len(keys); print('days',D,day[0],day[-1],'stocks',N)
def put(lf,cols):
    x=lf.join(kx,on='k').join(ix,on='d').select('i','j',*cols).collect(engine='streaming'); i=x['i'].to_numpy(); j=x['j'].to_numpy(); out=[]
    for c in cols: a=np.full((D,N),np.nan,np.float32); a[i,j]=x[c].cast(pl.Float32).to_numpy(); out.append(a)
    return out
MV,=put(m,['v'])
Op,Hi,Lo,Cl,Vo=put(pl.scan_parquet(O+'ohlcv.parquet').with_columns(n('t').alias('k')),['open','high','low','close','volume']); gc.collect()
f=pl.scan_parquet(S+'ftd.parquet').with_columns(n('t').alias('k'))
cu=f.select('cusip').unique().collect()['cusip'].sort().to_list(); cx=pl.DataFrame({'cusip':cu,'c':np.arange(1,len(cu)+1,dtype=np.int32)}).lazy()
x=f.join(cx,on='cusip').join(kx,on='k').join(ix,on='d').select('i','j','p','c').collect(engine='streaming'); FP=np.full((D,N),np.nan,np.float32); CU=np.zeros((D,N),np.int32); FP[x['i'].to_numpy(),x['j'].to_numpy()]=x['p'].to_numpy(); CU[x['i'].to_numpy(),x['j'].to_numpy()]=x['c'].to_numpy()
np.savez('/home/claude/work/dolt/grid7.npz',MV=MV,Op=Op,Hi=Hi,Lo=Lo,Cl=Cl,Vo=Vo,FP=FP,CU=CU); pickle.dump((day,keys,cu),open('/home/claude/work/dolt/grid7.pkl','wb')); print('cells: MIDAS',int(np.isfinite(MV).sum()),'DoltHub close',int(np.isfinite(Cl).sum()),'SEC price',int(np.isfinite(FP).sum()))
