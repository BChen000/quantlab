import zipfile, glob, io, polars as pl, numpy as np, pickle, os
def big(f):
    z=zipfile.ZipFile(f); i=max(z.infolist(),key=lambda x:x.file_size); b=z.read(i); return big(io.BytesIO(b)) if b[:2]==b'PK' else b
O='/home/claude/work/dolt/'; day,keys,cu=pickle.load(open(O+'grid7.pkl','rb')); ix=pl.DataFrame({'d':day,'i':np.arange(len(day),dtype=np.int32)}); kx=pl.DataFrame({'k':keys,'j':np.arange(len(keys),dtype=np.int32)}); K=np.zeros((len(day),len(keys)),np.int8)
for f in sorted(glob.glob('/home/claude/sec/midas/*.zip')):
    d=pl.read_csv(big(f),infer_schema_length=0).filter(pl.col('Security')=='Stock').select(pl.col('Date').str.replace(r'\.0$','').str.to_date('%Y%m%d',strict=False).alias('d'),pl.col('Ticker').str.to_uppercase().str.replace_all(r'[^A-Z0-9]','').alias('k'),pl.col('McapRank').cast(pl.Float32,strict=False).fill_null(0).alias('r')).join(ix,on='d').join(kx,on='k'); K[d['i'].to_numpy(),d['j'].to_numpy()]=d['r'].to_numpy()
np.save(O+'mcaprank.npy',K); print(np.bincount(K[2000]))
