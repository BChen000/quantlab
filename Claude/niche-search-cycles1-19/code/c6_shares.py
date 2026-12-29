import polars as pl, glob, zipfile, os, datetime as dt, pickle
S='/home/claude/sec/'; F=pl.read_parquet(S+'fin.parquet').select('adsh','cik','form','period','filed'); I={r[0]:r[1:] for r in F.iter_rows()}; W=['WeightedAverageNumberOfSharesOutstandingBasic','WeightedAverageNumberOfShareOutstandingBasicAndDiluted']; out=[]
for f in sorted(glob.glob(S+'fs/*.zip')):
    z=zipfile.ZipFile(f); tmp='/tmp/num2.txt'
    with z.open('num.txt') as a, open(tmp,'wb') as b:
        for l in a:
            if b'WeightedAverageNumberOfShare' in l or l.startswith(b'adsh'): b.write(l)
    h=open(tmp,encoding='latin1').readline().strip().split('\t'); n=pl.read_csv(tmp,separator='\t',quote_char=None,infer_schema_length=0,truncate_ragged_lines=True,encoding='utf8-lossy').filter(pl.col('tag').is_in(W)&(pl.col('coreg').is_null()|(pl.col('coreg')=='')))
    if 'segments' in h: n=n.filter(pl.col('segments').is_null()|(pl.col('segments')==''))
    V={}
    for a,t,d,q,v in n.select('adsh','tag','ddate','qtrs','value').iter_rows():
        if a in I and v: V.setdefault(a,{})[(t,q,dt.datetime.strptime(d,'%Y%m%d').date())]=float(v)
    for a,x in V.items():
        c,form,per,fl=I[a]; Q='1' if form=='10-Q' else '4'
        for t in W:
            p=[v for (k,q,d),v in x.items() if k==t and q==Q and abs((per-d).days)<=16]; y=[v for (k,q,d),v in x.items() if k==t and q==Q and 349<=(per-d).days<=381]
            if p and y and y[0]>0: out.append((a,c,fl,p[0]/y[0])); break
os.remove(tmp); pickle.dump(out,open(S+'shares.pkl','wb')); print(len(out),'filings with share change;',sum(.7<=x[3]<=.97 for x in out),'shrinkers')
