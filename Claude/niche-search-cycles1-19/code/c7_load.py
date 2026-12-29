import polars as pl, glob, zipfile, datetime as dt, re, os, io
def big(f):
    z=zipfile.ZipFile(f); i=max(z.infolist(),key=lambda x:x.file_size); b=z.read(i)
    return big(io.BytesIO(b)) if b[:2]==b'PK' else b
S='/home/claude/sec/'
if not os.path.exists(S+'midas.parquet'):
    P=[]
    for f in sorted(glob.glob(S+'midas/*.zip')):
        d=pl.read_csv(big(f),infer_schema_length=0).select('Date','Security','Ticker',"TradeVolForHidden('000)"); d.columns=['d','typ','t','v']
        P.append(d.filter(pl.col('typ')=='Stock').with_columns(pl.col('d').str.replace(r'\.0$','').str.to_date('%Y%m%d',strict=False),pl.col('v').cast(pl.Float64,strict=False)*1000).select('d','t','v'))
    m=pl.concat(P).drop_nulls(['d','t']).unique(['d','t'],keep='first').sort('t','d'); assert m['d'].max()<=dt.date(2022,12,31); m.write_parquet(S+'midas.parquet'); print('midas',m.height,m['t'].n_unique(),m['d'].min(),m['d'].max())
if os.path.exists(S+'ftd.parquet'): raise SystemExit
P=[]
for f in sorted(glob.glob(S+'ftd/*.zip')):
    b=big(f).decode('latin1').replace('"','').replace('\r',''); L=[l for l in b.split('\n') if l.count('|')>=5]; R=[l.split('|') for l in L[1:]] 
    x=pl.DataFrame([[r[0] for r in R],[r[1] for r in R],[r[2].strip() for r in R],[r[-1].strip() for r in R]],schema=['d','cusip','t','p']).with_columns(pl.col('d').str.to_date('%Y%m%d',strict=False),pl.col('p').cast(pl.Float32,strict=False)).drop_nulls(['d','p']).filter(pl.col('p')>0); P.append(x); del R,L,b
x=pl.concat(P).unique(['d','t'],keep='first').sort('t','d'); assert x['d'].max()<=dt.date(2022,12,31)
x.write_parquet(S+'ftd.parquet'); print('ftd',x.height,x['t'].n_unique(),x['d'].min(),x['d'].max())
