import zipfile, glob, polars as pl
C='NetCashProvidedByUsedInOperatingActivities,NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'.split(','); V='CommonStockDividendsPerShareDeclared,CommonStockDividendsPerShareCashPaid,PaymentsOfDividendsCommonStock,PaymentsOfDividends,DividendsCommonStock,DividendsCommonStockCash'.split(',')
B=[t.encode() for t in C+V]; P=[]
for f in sorted(glob.glob('/home/claude/sec/fs/*.zip')):
    z=zipfile.ZipFile(f); s=pl.read_csv(z.read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['adsh','cik','form','period','filed'],truncate_ragged_lines=True,encoding='utf8-lossy').filter(pl.col('form').is_in(['10-K','10-Q','10-K405','10-KT'])); b=[]
    with z.open('num.txt') as h:
        hd=h.readline().decode().rstrip('\n').split('\t'); ix=[hd.index(k) for k in ('adsh','tag','ddate','qtrs','value')]; ic=[hd.index(k) for k in ('coreg','segments') if k in hd]
        for l in h:
            if b'NetCashProvidedByUsedInOperating' in l or b'Dividend' in l:
                r=l.decode('latin1').rstrip('\n').split('\t')
                if r[ix[1]] in C or r[ix[1]] in V:
                    if all(not r[k] for k in ic): b.append([r[k] for k in ix])
    if not b: continue
    n=pl.DataFrame(list(map(list,zip(*b))),schema=['adsh','tag','ddate','q','v']).with_columns(pl.col('v').cast(pl.Float64,strict=False)).drop_nulls('v').join(s,on='adsh').filter(pl.col('ddate')==pl.col('period'))
    a=n.with_columns(pl.when(pl.col('tag').is_in(C)&(pl.col('q')=='4')).then('v').alias('cfo'),pl.when(pl.col('tag').is_in(V)&(pl.col('v')>0)).then('v').alias('dv')).group_by('adsh').agg(pl.col('cfo').drop_nulls().first(),pl.col('dv').max())
    P.append(s.join(a,on='adsh',how='left'))
x=pl.concat(P).with_columns(pl.col('cik').cast(pl.Int64),pl.col('filed').str.to_date('%Y%m%d',strict=False),pl.col('period').str.to_date('%Y%m%d',strict=False)).unique('adsh').sort('cik','filed'); x.write_parquet('/home/claude/sec/cashdiv.parquet'); print(x.height,x['cfo'].count(),x['dv'].count(),x['filed'].max())
