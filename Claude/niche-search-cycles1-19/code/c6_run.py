import pickle, numpy as np, polars as pl, datetime as dt, glob, zipfile, gzip, re, json, csv, warnings, sys
warnings.filterwarnings('ignore')
S='/home/claude/sec/'; O='/home/claude/work/dolt/'; R='/home/claude/work/ind/'
days,use,_=pickle.load(open(O+'meta.pkl','rb')); M=pickle.load(open(O+'cikmap.pkl','rb')); D=np.array(days,dtype='datetime64[D]'); ti={t:i for i,t in enumerate(use)}
z=np.load(O+'adj.npz'); AO,AC,CL,DV=z['O'],z['C'],z['Cl'],z['DV']; G=z['G']; n,m=AO.shape
FC=np.full((n,m),np.nan); FR=np.full((n,m),np.nan,np.float32); last=np.full(m,np.nan); lr=np.full(m,np.nan)
for i in range(n): k=np.isfinite(AC[i]); last[k]=AC[i][k]; lr[k]=CL[i][k]; FC[i]=last; FR[i]=lr
lastday=np.array([np.where(np.isfinite(AC[:,j]))[0].max() if np.isfinite(AC[:,j]).any() else -1 for j in range(m)])
def tick(c,d):
    L=M.get(c); 
    if not L: return None
    a=[x for x in L if x[0]<=d]; b=max(a,key=lambda x:x[0]) if a else min(L,key=lambda x:x[0])
    if not a and (b[0]-d).days>365: return None
    act=[x for x in a if x[1]>=d]
    if act: b=max(act,key=lambda x:x[3])
    return ti[b[2]]
def insider():
    P={}; mo=re.compile(r'pref|warrant|note|debent|unit|bond|right',re.I)
    for f in sorted(glob.glob(S+'ins/*.zip')):
        q=zipfile.ZipFile(f); N={x.upper().split('/')[-1]:x for x in q.namelist()}
        rd=lambda k,c:pl.read_csv(q.read(N[k]),separator='\t',quote_char=None,infer_schema_length=0,columns=c,truncate_ragged_lines=True,encoding='utf8-lossy')
        t=rd('NONDERIV_TRANS.TSV',['ACCESSION_NUMBER','SECURITY_TITLE','TRANS_CODE','TRANS_ACQUIRED_DISP_CD','TRANS_SHARES','TRANS_PRICEPERSHARE']).filter((pl.col('TRANS_CODE')=='P')&(pl.col('TRANS_ACQUIRED_DISP_CD')=='A')).with_columns(pl.col('TRANS_SHARES').cast(pl.Float64,strict=False).alias('s'),pl.col('TRANS_PRICEPERSHARE').cast(pl.Float64,strict=False).alias('p')).filter((pl.col('s')>0)&(pl.col('p')>0)&~pl.col('SECURITY_TITLE').fill_null('').str.contains('(?i)pref|warrant|note|debent|unit|bond|right')).with_columns((pl.col('s')*pl.col('p')).alias('v')).group_by('ACCESSION_NUMBER').agg(pl.col('v').sum())
        s=rd('SUBMISSION.TSV',['ACCESSION_NUMBER','FILING_DATE','DOCUMENT_TYPE','ISSUERCIK']).filter(pl.col('DOCUMENT_TYPE')=='4')
        o=rd('REPORTINGOWNER.TSV',['ACCESSION_NUMBER','RPTOWNERCIK','RPTOWNER_RELATIONSHIP']).filter(pl.col('RPTOWNER_RELATIONSHIP').fill_null('').str.contains('(?i)director|officer')).group_by('ACCESSION_NUMBER',maintain_order=True).agg(pl.col('RPTOWNERCIK').first())
        for v,d,c,w in t.join(s,on='ACCESSION_NUMBER').join(o,on='ACCESSION_NUMBER').select('v','FILING_DATE','ISSUERCIK','RPTOWNERCIK').iter_rows(): P.setdefault(int(c),[]).append((dt.datetime.strptime(d,'%d-%b-%Y').date(),w,v))
    E=[]
    for c,L in P.items():
        L.sort(key=lambda x:x[0]); la=dt.date(1900,1,1); ds=sorted({x[0] for x in L})
        for d in ds:
            if (d-la).days<180: continue
            s={}
            for a,w,v in L:
                if d-dt.timedelta(30)<=a<=d: s[w]=s.get(w,0)+v
            if sum(v>=1e4 for v in s.values())>=3: E.append((c,d)); la=d
    return E
def fin_events():
    f=pl.read_parquet(S+'fin.parquet').sort('cik','period','filed').unique(['cik','period','form'],keep='first').sort('cik','period'); T=pickle.load(open(S+'tags.pkl','rb')); g={}
    for r in f.iter_rows(named=True): g.setdefault(r['cik'],[]).append(r)
    qk=lambda d:d.year*4+(d.month-1)//3; X={2:[],3:[],6:[]}; E={2:[],3:[],5:[],6:[],7:[]}
    for c,L in g.items():
        for i,r in enumerate(L):
            y=next((x for x in L[max(0,i-6):i] if 355<=(r['period']-x['period']).days<=375 and x['form']==r['form'] and x['filed']<r['filed']),None)
            if r['form']=='10-Q' and None not in (r['ni'],r['nip'],r['rev'],r['revp'],r['assets']) and r['revp']>=5e6 and r['assets']>0: X[2].append((qk(r['filed']),c,r['filed'],(r['ni']-r['nip'])/r['assets'],r['rev']/r['revp']-1))
            if y is None: continue
            if (r['filed']-r['period']).days<=(y['filed']-y['period']).days-7: E[5].append((c,r['filed']))
            if None not in (r['dr'],y['dr'],y['assets']) and y['assets']>0 and y['dr']>=.01*y['assets']: X[3].append((qk(r['filed']),c,r['filed'],(r['dr']-y['dr'])/y['assets']))
            a,b=T.get(r['adsh']),T.get(y['adsh'])
            if a is not None and b is not None and min(len(a),len(b))>=30: k=len(np.intersect1d(a,b,assume_unique=True)); X[6].append((qk(r['filed']),c,r['filed'],k/(len(a)+len(b)-k)))
    E[7]=[(c,f) for a,c,f,x in pickle.load(open(S+'shares.pkl','rb')) if .70<=x<=.97]
    for k,pc in ((2,80),(3,90),(6,80)):
        by={}
        for x in X[k]: by.setdefault(x[0],[]).append(x)
        for q,L in by.items():
            pv=by.get(q-1,[])
            if len(pv)<100: continue
            th=[np.percentile([x[a] for x in pv],pc) for a in range(3,len(pv[0]))]
            E[k]+=[(x[1],x[2]) for x in L if all(x[3+a]>th[a] for a in range(len(th)))]
    return E
def index_events():
    sp=[];acc={}
    for f in sorted(glob.glob(S+'idx/*.gz')):
        for l in gzip.open(f,'rt',encoding='latin1'):
            p=l.rstrip('\n').split('|')
            if len(p)!=5: continue
            if p[2]=='10-12B': sp.append((int(p[0]),dt.date.fromisoformat(p[3])))
            elif p[2]=='SC 13D': acc.setdefault(p[4].split('/')[-1],[]).append((int(p[0]),dt.date.fromisoformat(p[3])))
    a13=[]
    for L in acc.values():
        c={x for x in L if x[0] in M}
        if len({x[0] for x in c})==1: a13.append(next(iter(c)))
    first={}
    for c,d in sorted(sp,key=lambda x:x[1]): first.setdefault(c,d)
    s=[]
    for c,d in first.items():
        for a,b,t,k in M.get(c,[]):
            j=ti[t]; w=np.where(np.isfinite(AC[:,j]))[0]; w0=[i for i in w if D[i]>np.datetime64(d)]
            if not w0 or w0[0]==0: continue
            i=w0[0]; prior=np.isfinite(AC[max(0,i-60):i,j]).any()
            if not prior and (days[i]-d).days<=365: s.append((c,j,i)); break
    return s,a13
cache={}
def univ(i):
    if i not in cache:
        v=np.nanmedian(DV[i-60:i],axis=0); c=CL[i-1]; mo=AC[i-1]/AC[i-127]-1; ok=(c>=2)&(v>=2e5)&(v<=2e7)&(np.isfinite(DV[i-60:i]).sum(0)>=50)&np.isfinite(mo)&(mo<10)&np.isfinite(AO[i]); cache[i]=(ok,np.log(np.where(v>0,v,np.nan)).astype(np.float32),mo.astype(np.float32))
    return cache[i]
def ret(i,h,j):
    x=AO[i+h,j].copy(); b=~np.isfinite(x); x[b]=FC[i+h-1,j][b]; r=x/AO[i,j]-1; dead=lastday[j]<i+h; low=dead&(FR[i+h-1,j]<1); r[low]=(1+r[low])*.7-1; return r
def evaluate(ev,gap,spin=False,name=''):
    c=dict(raw=len(ev),no_ticker=0,no_window=0,outside_limits=0,used=0); L=[]
    if spin: L=[(j,i+21) for _,j,i in ev]
    else:
        lastc={}
        for q,d in sorted(ev,key=lambda x:x[1]):
            if q in lastc and (d-lastc[q]).days<gap: continue
            lastc[q]=d; j=tick(q,d)
            if j is None: c['no_ticker']+=1; continue
            L.append((j,int(np.searchsorted(D,np.datetime64(d),side='right'))))
    sig={}
    for j,i in L: sig.setdefault(j,[]).append(i)
    ban=np.zeros((n,m),bool)
    for j,v in sig.items():
        for i in v:
            if i<n: ban[i:min(n,i+126),j]=True
    rows=[];XS=[]
    for j,i in L:
        if i<(22 if spin else 127) or i+63>=n: c['no_window']+=1; continue
        if spin:
            v=np.nanmedian(DV[i-20:i],axis=0); ok=(CL[i-1]>=2)&(v>=2e5)&(v<=2e7)&np.isfinite(AO[i]); lv=np.log(np.where(v>0,v,np.nan)); mo=np.zeros(m)
        else: ok,lv,mo=univ(i)
        if not ok[j]: c['outside_limits']+=1; continue
        q=ok&~ban[i]; q[j]=False; w=np.where(q)[0]
        if len(w)<50: c['no_window']+=1; continue
        e=((lv[w]-lv[j])/np.nanstd(lv[w]))**2+(0 if spin else ((mo[w]-mo[j])/np.std(mo[w]))**2); k=w[np.argpartition(e,20)[:21]]; k=k[np.argsort(e[np.searchsorted(w,k)])]
        g=np.concatenate([[j],k]); r=ret(i,63,g); r2=ret(i,21,g[:21]); r5=ret(i+5,63,g[:21]) if i+68<n and np.isfinite(AO[i+5,g[:21]]).all() else None
        rows.append((use[j],days[i],r[0],r[0]-r[1:21].mean(),r2[0]-r2[1:].mean(),(r5[0]-r5[1:].mean()) if r5 is not None else np.nan,float(np.exp(lv[j])),float(mo[j]))); XS.append(r[1:]); c['used']+=1
    return c,rows,np.array(XS)
def stats(rows,XS,f,seed=6):
    I=[a for a,r in enumerate(rows) if f(r[1])]
    if len(I)<30: return dict(n=len(I))
    g={};
    for a in I: g.setdefault((rows[a][1].year,rows[a][1].month),[]).append(a)
    B=[];h=[]
    for k in sorted(g):
        h+=g[k]
        if len(h)>=3: B.append(np.array(h)); h=[]
    x=np.array([r[3] for r in rows]); mean=lambda v:np.array([v[b].mean() for b in B]); mm=mean(x); T=mm.mean(); rng=np.random.default_rng(seed); K=XS.shape[1]; S0=XS.sum(1); nu=[]
    for _ in range(2000): p=XS[np.arange(len(XS)),rng.integers(0,K,len(XS))]; nu.append(mean(p-(S0-p)/(K-1)).mean())
    nu=np.array(nu); s=np.sort(x[I])[::-1]; x5=np.array([r[5] for r in rows]); x21=np.array([r[4] for r in rows]); k5=[a for a in I if np.isfinite(x5[a])]
    return dict(n=len(I),months=len(B),gap=round(T,4),p=round(float((1+(nu>=T).sum())/2001),4),z=round(float(T/nu.std()),2),after1=round(T-.01,4),p_after1=round(float((1+(nu>=T-.01).sum())/2001),4),after2=round(T-.02,4),per_trade=round(float(x[I].mean()),4),median=round(float(np.median(x[I])),4),hit=round(float((x[I]>0).mean()),3),best1pct=round(float(s[:max(1,len(I)//100)].sum()/s.sum()),2) if s.sum()>0 else None,top_month=round(float(mm.max()/mm.sum()),3) if mm.sum()>0 else None,late5=round(float(x5[k5].mean()),4),hold21=round(float(x21[I].mean()),4))
if __name__=='__main__':
    E={}; E[1]=insider(); yr={}
    for c,d in E[1]: yr[d.year]=yr.get(d.year,0)+1
    print('cluster buys by year',dict(sorted(yr.items())),flush=True)
    E.update(fin_events()); s,a=index_events(); E[4]=s; E[8]=a; pickle.dump(E,open(S+'events6.pkl','wb')); print({k:len(v) for k,v in sorted(E.items())},flush=True)
