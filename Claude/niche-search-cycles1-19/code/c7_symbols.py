import zipfile, glob, polars as pl
P=[]
for f in sorted(glob.glob('/home/claude/sec/ins/*.zip')):
    q=zipfile.ZipFile(f); N={x.upper().split('/')[-1]:x for x in q.namelist()}
    s=pl.read_csv(q.read(N['SUBMISSION.TSV']),separator='\t',quote_char=None,infer_schema_length=0,columns=['FILING_DATE','ISSUERCIK','ISSUERTRADINGSYMBOL'],truncate_ragged_lines=True,encoding='utf8-lossy')
    P.append(s.select(pl.col('ISSUERCIK').cast(pl.Int64,strict=False).alias('cik'),pl.col('FILING_DATE').str.to_date('%d-%b-%Y',strict=False).alias('d'),pl.col('ISSUERTRADINGSYMBOL').fill_null('').str.to_uppercase().str.replace(r'^\W*(NYSE|NASDAQ|NASD|AMEX|OTC\w*|NYSE\s*MKT|NASDAQ\s*\w*)\s*[:\-]\s*','').str.replace_all(r'["()\[\]]','').str.strip_chars().str.split_exact(';',0).struct.field('field_0').str.split_exact(',',0).struct.field('field_0').str.replace_all(r'[^A-Z0-9]','').alias('k')))
x=pl.concat(P).filter(pl.col('k').str.len_chars().is_between(1,6)).group_by('cik','k','d').len().sort('cik','d'); x.write_parquet('/home/claude/sec/symmap.parquet'); print(x.height,x['cik'].n_unique(),x['k'].n_unique())
