import zipfile, glob, polars as pl, io
P=[]
for f in sorted(glob.glob('/home/claude/sec/fs/*.zip')):
    z=zipfile.ZipFile(f); s=pl.read_csv(z.read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['adsh','cik','filed'],truncate_ragged_lines=True,encoding='utf8-lossy')
    b=[]
    with z.open('num.txt') as h:
        hd=h.readline().decode().rstrip('\n').split('\t')
        for l in h:
            if b'SplitConversionRatio' in l or b'ReverseStockSplit' in l or b'StockSplitRatio' in l: b.append(l.decode('latin1').rstrip('\n').split('\t'))
    if not b: continue
    ia,it,iv,idt=(hd.index(k) for k in ('adsh','tag','value','ddate')); n=pl.DataFrame([[r[ia] for r in b],[r[it] for r in b],[r[iv] for r in b],[r[idt] for r in b]],schema=['adsh','tag','v','ddate']).with_columns(pl.col('v').cast(pl.Float64,strict=False)).drop_nulls('v').filter(pl.col('v')>0)
    P.append(n.join(s,on='adsh').select(pl.col('cik').cast(pl.Int64),pl.col('filed').str.to_date('%Y%m%d',strict=False),'v','ddate','tag'))
x=pl.concat(P).unique(); print(x.height,x['cik'].n_unique(),x['filed'].min(),x['filed'].max()); print(x.group_by('tag').len().sort('len',descending=True).head(6)); x.write_parquet('/home/claude/sec/splitratio.parquet')
