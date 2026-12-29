import zipfile, glob, polars as pl; from multiprocessing import Pool
K={b'WeightedAverageNumberOfSharesOutstandingBasic':3,b'WeightedAverageNumberOfDilutedSharesOutstanding':2,b'WeightedAverageNumberOfShareOutstandingBasicAndDiluted':2,b'CommonStockSharesOutstanding':1}
def one(f):
    z=zipfile.ZipFile(f); s=pl.read_csv(z.read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['adsh','form','period'],truncate_ragged_lines=True,encoding='utf8-lossy').filter(pl.col('form').is_in(['10-K','10-Q'])); P={a:(p or '',fm) for a,fm,p in s.iter_rows()}; B={}
    with z.open('num.txt') as h:
        hd=h.readline().decode().rstrip('\n').split('\t'); a,t,d,q,v=(hd.index(k) for k in ('adsh','tag','ddate','qtrs','value')); ic=[hd.index(k) for k in ('coreg','segments') if k in hd]
        for l in h:
            r=l.split(b'\t')
            if r[t] not in K or any(r[k] for k in ic): continue
            ad=r[a].decode(); p=P.get(ad); w=K[r[t]]
            if not p or r[d].decode()!=p[0] or (w>1 and r[q]!=(b'4' if p[1]=='10-K' else b'1')): continue
            try: x=float(r[v])
            except ValueError: continue
            if x>1e4 and w>B.get(ad,(0,0))[0]: B[ad]=(w,x)
    return [(k,x,w) for k,(w,x) in B.items()]
if __name__=='__main__':
    with Pool(2) as p: R=[r for y in p.imap_unordered(one,sorted(glob.glob('/home/claude/sec/fs/*.zip'))) for r in y]
    x=pl.DataFrame(R,schema=['adsh','shares','kind'],orient='row').unique('adsh'); x.write_parquet('/home/claude/sec/shares19.parquet'); print(x.height,x['kind'].value_counts())
