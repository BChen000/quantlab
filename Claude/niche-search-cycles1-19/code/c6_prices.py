import polars as pl, numpy as np, datetime as dt, glob, zipfile, io, re, pickle
O='/home/claude/work/dolt/'; S='/home/claude/sec/'
def clean(s):
    s=(s or '').upper().strip(); s=re.sub(r'(NASDAQ|NYSE|AMEX|OTC[A-Z]*|NYSE MKT|NYSEMKT|TSX)\s*[:\-]?\s*','',s); s=re.sub(r'[()\[\]"\'* ]','',s)
    return [re.sub(r'[^A-Z0-9]','',x) for x in re.split(r'[,;/]',s) if re.sub(r'[^A-Z0-9]','',x) and re.sub(r'[^A-Z0-9]','',x) not in ('NONE','NA','N','NULL')]
sub=[]
for f in sorted(glob.glob(S+'ins/*.zip')):
    z=zipfile.ZipFile(f); n=[x for x in z.namelist() if x.upper().endswith('SUBMISSION.TSV')][0]
    d=pl.read_csv(z.read(n),separator='\t',quote_char=None,infer_schema_length=0,columns=['FILING_DATE','ISSUERCIK','ISSUERTRADINGSYMBOL'],truncate_ragged_lines=True); sub.append(d)
sub=pl.concat(sub).with_columns(pl.col('FILING_DATE').str.to_date('%d-%b-%Y',strict=False).alias('f'),pl.col('ISSUERCIK').cast(pl.Int64,strict=False).alias('cik')).drop_nulls(['f','cik'])
u=sub.group_by('cik','ISSUERTRADINGSYMBOL').agg(pl.col('f').min().alias('a'),pl.col('f').max().alias('b'),pl.len().alias('n'))
p=pl.scan_parquet(O+'ohlcv.parquet'); syms=p.select(pl.col('t').unique()).collect()['t'].to_list(); norm={}
for s in syms: norm.setdefault(re.sub(r'[^A-Z0-9]','',s.upper()),[]).append(s)
M={}
for cik,s,a,b,n in u.iter_rows():
    for c in clean(s):
        for x in norm.get(c,[])[:1]: M.setdefault(cik,[]).append((a,b,x,n))
for k in M: M[k].sort()
pickle.dump(M,open(O+'cikmap.pkl','wb')); use=sorted({x[2] for v in M.values() for x in v}); print('companies mapped',len(M),'tickers used',len(use),'of',len(syms))
q=p.filter(pl.col('t').is_in(use)&(pl.col('open')>0)&(pl.col('close')>0)).collect().sort('t','d')
cnt=q.group_by('d').len().sort('d'); days=cnt.filter(pl.col('len')>1500)['d'].to_list(); di={d:i for i,d in enumerate(days)}; ti={t:i for i,t in enumerate(use)}
q=q.filter(pl.col('d').is_in(days)); a=q['d'].replace_strict(di,return_dtype=pl.Int32).to_numpy(); b=q['t'].replace_strict(ti,return_dtype=pl.Int32).to_numpy(); shp=(len(days),len(use))
def mat(c): m=np.full(shp,np.nan,np.float32); m[a,b]=q[c].to_numpy(); return m
Op,Hi,Lo,Cl,Vo=[mat(c) for c in ('open','high','low','close','volume')]
print('days',len(days),days[0],days[-1]); D=np.array(days,dtype='datetime64[D]')
fac=np.ones(shp,np.float64); known=set(); ns=0
for t,x,to,fo in pl.read_csv(O+'split.csv').iter_rows():
    if t in ti and to and fo:
        i=int(np.searchsorted(D,np.datetime64(x)))
        if 0<i<len(days): fac[i,ti[t]]*=to/fo; known.add((i,ti[t])); ns+=1
prev=np.full(shp,np.nan,np.float32); last=np.full(shp[1],np.nan,np.float32)
for i in range(shp[0]): prev[i]=last; ok=np.isfinite(Cl[i]); last[ok]=Cl[i][ok]
r=Op/prev; ks=[1.5,2,3,4,5,6,7,8,10,12,15,20,25,30,35,40,50,100]; tab=np.array(ks+[1/k for k in ks]); cand=np.argwhere((r>1.45)|(r<0.69)); det=[]
for i,j in cand:
    if any((i+z,j) in known for z in (-1,0,1)): continue
    x=float(r[i,j]); k=tab[np.argmin(abs(x/tab-1))]
    if abs(x/k-1)>.03 or i<6 or i+5>=shp[0]: continue
    after=np.nanmedian(Cl[i:i+5,j]); before=np.nanmedian(Cl[i-5:i,j])
    if not(after>0 and before>0) or abs(after/before/k-1)>.15: continue
    dv0=np.nanmedian(Cl[max(0,i-20):i,j]*Vo[max(0,i-20):i,j]); dv1=Cl[i,j]*Vo[i,j]; det.append((i,j,k,x,float(dv1/dv0) if dv0>0 else np.nan))
np.savez(O+'mats.npz',Op=Op,Hi=Hi,Lo=Lo,Cl=Cl,Vo=Vo,fac=fac,prev=prev); pickle.dump((days,use,det),open(O+'meta.pkl','wb')); print('table splits',ns,'detected extra',len(det))
