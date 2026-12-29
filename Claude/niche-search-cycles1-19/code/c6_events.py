import polars as pl, numpy as np, glob, zipfile, pickle, datetime as dt, gzip, os, sys, zlib
S='/home/claude/sec/'; O='/home/claude/work/dolt/'; M=pickle.load(open(O+'cikmap.pkl','rb'))
REV=['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueNet']
NI=['NetIncomeLoss','ProfitLoss']; DR=['ContractWithCustomerLiability','ContractWithCustomerLiabilityCurrent','ContractWithCustomerLiabilityNoncurrent','DeferredRevenue','DeferredRevenueCurrent','DeferredRevenueNoncurrent']
def one(f):
    z=zipfile.ZipFile(f); s=pl.read_csv(z.read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['adsh','cik','form','period','fy','fp','filed'],truncate_ragged_lines=True).with_columns(pl.col('cik').cast(pl.Int64))
    s=s.filter(pl.col('form').is_in(['10-K','10-Q'])&pl.col('cik').is_in(list(M))).with_columns(pl.col('period').str.to_date('%Y%m%d',strict=False),pl.col('filed').str.to_date('%Y%m%d',strict=False)).drop_nulls(['period','filed'])
    tmp='/tmp/num.txt'
    with z.open('num.txt') as a, open(tmp,'wb') as b:
        while (c:=a.read(1<<24)): b.write(c)
    hdr=open(tmp,encoding='latin1').readline().strip().split('\t'); seg='segments' in hdr
    n=pl.scan_csv(tmp,separator='\t',quote_char=None,infer_schema_length=0,truncate_ragged_lines=True,encoding='utf8-lossy').filter(pl.col('adsh').is_in(s['adsh'].to_list()))
    tags=n.select('adsh','tag').unique().collect(engine='streaming')
    w=n.filter(pl.col('tag').is_in(REV+NI+DR+['Assets','EntityCommonStockSharesOutstanding'])&(pl.col('coreg').is_null()|(pl.col('coreg')==''))); 
    if seg: w=w.filter(pl.col('segments').is_null()|(pl.col('segments')==''))
    w=w.select('adsh','tag','ddate','qtrs','uom','value').collect(engine='streaming').with_columns(pl.col('ddate').str.to_date('%Y%m%d',strict=False),pl.col('value').cast(pl.Float64,strict=False)).drop_nulls(); os.remove(tmp)
    V={}
    for a,t,d,q,u,v in w.iter_rows(): V.setdefault(a,{}).setdefault((t,q),{})[d]=v
    T={}
    for a,t in tags.iter_rows(): T.setdefault(a,[]).append(zlib.crc32(t.encode()))
    rows=[]
    for a,c,form,per,fy,fp,fl in s.select('adsh','cik','form','period','fy','fp','filed').iter_rows():
        x=V.get(a,{}); g=lambda t,q,lo,hi:next((v for d,v in x.get((t,q),{}).items() if lo<=(per-d).days<=hi),None)
        ni=nip=rv=rvp=None
        for t in NI:
            p,q=g(t,'1',-16,16),g(t,'1',349,381)
            if p is not None and q is not None: ni,nip=p,q; break
        for t in REV:
            p,q=g(t,'1',-16,16),g(t,'1',349,381)
            if p is not None and q is not None and (rv is None or p>rv): rv,rvp=p,q
        at=g('Assets','0',-16,16); dr=None
        for tot,cu,nc in (DR[:3],DR[3:]):
            A,B,C=(g(k,'0',-16,16) for k in (tot,cu,nc)); y=[v for v in (A,(B or 0)+(C or 0) if (B is not None or C is not None) else None) if v is not None]
            if y: dr=max(y); break
        sh=[v for (t,q),m in x.items() if t=='EntityCommonStockSharesOutstanding' for d,v in m.items() if -120<=(per-d).days<=30]
        rows.append((a,c,form,per,fp,fl,ni,nip,rv,rvp,at,dr,max(sh) if sh else None))
    return rows,{a:np.unique(np.array(v,dtype=np.uint32)) for a,v in T.items()}
if __name__=='__main__':
    R=[];T={}
    for f in sorted(glob.glob(S+'fs/*.zip')):
        c=S+'cache_'+os.path.basename(f)[:-4]+'.pkl'
        if os.path.exists(c): r,t=pickle.load(open(c,'rb'))
        else: r,t=one(f); pickle.dump((r,t),open(c,'wb')); print(os.path.basename(f),len(r),flush=True)
        R+=r;T.update(t)
    d=pl.DataFrame(R,schema=['adsh','cik','form','period','fp','filed','ni','nip','rev','revp','assets','dr','shares'],orient='row',infer_schema_length=None); d.write_parquet(S+'fin.parquet'); pickle.dump(T,open(S+'tags.pkl','wb')); print(d.height,d.select(pl.all().is_not_null().mean()).to_dicts())
