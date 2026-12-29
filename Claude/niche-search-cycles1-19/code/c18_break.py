import sys; sys.path.insert(0,'code'); import numpy as np, polars as pl, glob, json, datetime as dt, subprocess, time, warnings; warnings.filterwarnings('ignore')
import c7_run as R
S='/home/claude/sec/'; q0=np.load(R.O+'sig13.npz'); F=q0['F'].astype(int); SIC=q0['SIC']//100; Z4=np.load(R.O+'sig16.npz')['Z'][4]; n,m=R.n,R.m; A=R.A; day=R.day; out={}
x=pl.concat([pl.read_parquet(f) for f in sorted(glob.glob(S+'x16_*.parquet'))]).filter(pl.col('tag').is_in(['GrossProfit','CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold','Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax','Assets'])); D={}
for ad,tg,q,pv,v,c,fm,pe,fi in x.iter_rows(): D.setdefault((c,pe,fm),{}).setdefault(ad,dict(filed=fi,cik=c,form=fm,period=pe))[(tg,q,pv)]=v
rows={}
def gp(r,q,w):
    v=r.get(('GrossProfit',q,w))
    if v is not None: return v
    rv=next((r[(t,q,w)] for t in ('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax') if (t,q,w) in r),None); c=next((r[(t,q,w)] for t in ('CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold') if (t,q,w) in r),None); return rv-c if rv is not None and c is not None else None
for k,v in D.items(): ad,r=min(v.items(),key=lambda z:z[1]['filed']); rows.setdefault(k[0],[]).append(dict(r,adsh=ad))
T=np.full_like(Z4,np.nan); FD=np.array([day[i] for i in F],dtype='datetime64[D]'); C={}; src={}
for c,L in rows.items():
    L.sort(key=lambda r:(r['period'],r['filed'])); fy=None; add=0
    for r in L:
        a=r.get(('Assets',0,0)); d=dt.date(int(r['filed'][:4]),int(r['filed'][4:6]),int(r['filed'][6:])); t=None
        if r['form']=='10-K': g=gp(r,4,0); fy=g; add=0; fp=r['period']; t=g
        else:
            g,h=gp(r,1,0),gp(r,1,1)
            if fy is not None and g is not None and h is not None and (int(r['period'][:4])*12+int(r['period'][4:6])-int(fp[:4])*12-int(fp[4:6]))<=10: add+=g-h; t=fy+add
            elif g is None or h is None: fy=None
        if d<dt.date(2011,1,1) or not a or a<=0: continue
        i0=int(np.searchsorted(FD,np.datetime64(d),side='right')); i1=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(130,'D'),side='right'))
        if i1<=i0: continue
        j=R.tick(c,d)
        if j is None: continue
        if t is not None: T[i0:i1,j]=t/a
        for u in range(i0,i1): src[(u,j)]=(c,r['adsh'],r['form'],g,a)
LO=R.LO.astype(int)
def fwd(a):
    i=F[a]; e=F[a+1] if a+1<len(F) else n-1; l0,l1=LO[i],LO[e]; J=np.arange(m); ok=(l0>=0)&(i-l0<=5)&(R.SEG[np.maximum(l0,0),J]==R.SEG[np.maximum(l1,0),J]); r=np.where(ok,A[np.maximum(l1,0),J]/A[np.maximum(l0,0),J]-1,np.nan); gone=(e-l1>10)&(e-R.LS[e]>5); low=gone&(R.PX[np.maximum(l1,0),J]<1); r=np.where(low,(1+r)*.7-1,r); return r,gone
def study(Z,pen=None,ind=True):
    top=[];bot=[];al=[];turn=[];prev=set(); cost=[]; w=[]
    for a in range(len(F)):
        ok,lv,mo,px=R.univ(int(F[a])+1); r,gone=fwd(a); g=np.where(ok&np.isfinite(Z[a])&np.isfinite(r))[0]
        if len(g)<200: continue
        if pen is not None: r=np.where(gone,(1+r)*(1-pen)-1,r)
        s=SIC[g] if ind else np.zeros(len(g),int); u=[];v=[];z=Z[a][g]; allu=[]
        for k in np.unique(s):
            h=g[s==k]
            if len(h)<5: continue
            o=h[np.argsort(Z[a][h],kind='stable')]; c=max(1,round(len(h)/5)); v+=o[:c].tolist(); u+=o[-c:].tolist(); allu+=h.tolist()
        top.append(r[u].mean()); bot.append(r[v].mean()); al.append(r[allu].mean()); now=set(u); tr=1-len(now&prev)/len(now); prev=now; turn.append(tr); cost.append(tr*np.mean([R.spread(int(F[a])+1,j) for j in u])); w.append(a)
    top,bot,al,cost=map(np.array,(top,bot,al,cost)); Y=np.array([day[F[a]].year for a in w]); f=lambda y:dict(year=round(float(y.mean()*12),4),z=round(float(y.mean()/(y.std(ddof=1)/len(y)**.5)),2)); return dict(top_minus_average=f(top-al),top_minus_average_after_cost=f(top-al-cost),first_half=f((top-al-cost)[Y<=2017]),second_half=f((top-al-cost)[Y>=2018]),bottom_minus_average=f(bot-al),top_minus_bottom=f(top-bot),turnover_month=round(float(np.mean(turn[1:])),3))
def fm(Z):
    B=[]; rk=lambda v:np.argsort(np.argsort(v))/len(v)*2-1
    for a in range(len(F)):
        ok,lv,mo,px=R.univ(int(F[a])+1); r,_=fwd(a); i=F[a]; L=np.diff(np.log(np.where(np.isfinite(A[i-60:i+1]),A[i-60:i+1],np.nan)),axis=0); vo=np.nanstd(L,0); g=np.where(ok&np.isfinite(Z[a])&np.isfinite(r)&np.isfinite(vo))[0]
        if len(g)<200: continue
        k=SIC[g]; X=np.c_[rk(Z[a][g]),rk(lv[g]),rk(mo[g]),rk(vo[g]),rk(px[g]),(k[:,None]==np.unique(k)[None,:]).astype(float)]; b,*_=np.linalg.lstsq(X,np.clip(r[g],-1,2),rcond=None); B.append(b[0])
    B=np.array(B); return dict(best_minus_worst_stock_year=round(float(B.mean()*2*12),4),z=round(float(B.mean()/(B.std(ddof=1)/len(B)**.5)),2))
out['B second method']=study(Z4); out['B no industry groups']=study(Z4,ind=False); out['B regression']=fm(Z4); out['C trailing year']=study(T); out['C filled share']=[round(float(np.isfinite(Z4).mean()),3),round(float(np.isfinite(T).mean()),3)]; out['D extra 30% loss']=study(Z4,pen=.3); out['D extra 100% loss']=study(Z4,pen=1.); [print(k,v) for k,v in out.items()]
UA=open('/home/claude/.secret/sec_ua').read().strip(); rng=np.random.default_rng(18); good=bad=miss=0; B=[]; ks=list(src); rng.shuffle(ks); N=0
for u,j in ks:
    ok=R.univ(int(F[u])+1)[0]
    if N>=40: break
    if not ok[j] or not np.isfinite(Z4[u,j]): continue
    z=Z4[u][ok&np.isfinite(Z4[u])]; p=(z<Z4[u,j]).mean()
    if .2<p<.8: continue
    c,ad,fm_,g,a=src[(u,j)]; V={}
    for tg in ('GrossProfit','Assets','CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold','Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax'):
        t=subprocess.run(['curl','-s','-f','-m','40','-A',UA,f'https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/us-gaap/{tg}.json'],capture_output=True,text=True).stdout; time.sleep(.15)
        if t: V[tg]=[e for e in json.loads(t)['units'].get('USD',[]) if e['accn']==ad and e['filed']<='2022-12-31']
        del t
    N+=1; days=(80,100) if fm_=='10-Q' else (350,380); fl=lambda t:{e['val'] for e in V.get(t,[]) if 'start' in e and days[0]<=(dt.date.fromisoformat(e['end'])-dt.date.fromisoformat(e['start'])).days<=days[1]}
    aok=a in {e['val'] for e in V.get('Assets',[])}; gs=fl('GrossProfit'); rv=set().union(*[fl(t) for t in ('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax')]); cs=set().union(*[fl(t) for t in ('CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold')]); gok=g in gs or any(abs(x-y-g)<1 for x in rv for y in cs)
    if not V.get('Assets'): miss+=1
    elif aok and gok: good+=1
    else: bad+=1; B.append((R.keys[j],ad,g,a,aok,gok))
out['A data check']=dict(checked=N,match=good,wrong=bad,not_available=miss,details=[str(b) for b in B]); print(out['A data check']); json.dump(out,open('results/cycle18_break.json','w'),indent=1)
