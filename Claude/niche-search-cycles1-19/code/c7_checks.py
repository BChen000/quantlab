import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, polars as pl, json, datetime as dt, pickle, collections
from c7_events import clusters
S='/home/claude/sec/'; keep=pickle.load(open(S+'keep7.pkl','rb')); r,X=keep['open_market']; out={}
g=np.load(R.O+'grid7.npz')['FP']; F=np.full_like(g,np.nan); F[:-1]=g[1:]; ok=[];bad=[]
for a in sorted(r,key=lambda a:-a['gap'])[:40]:
    j,i=a['j'],a['i']; e=i+63; q=np.where(np.isfinite(F[i-3:i+4,j]))[0]; w=np.where(np.isfinite(F[e-3:e+4,j]))[0]
    if len(q) and len(w):
        s0,s1=i-3+q[np.argmin(abs(q-3))],e-3+w[np.argmin(abs(w-3))]; p0,p1=R.PX[s0,j],R.PX[s1,j]; k=abs(F[s0,j]/p0-1)<.03 and abs(F[s1,j]/p1-1)<.03; (ok if k else bad).append((a['t'],str(a['day']),float(F[s0,j]),float(p0),float(F[s1,j]),float(p1)))
    else: bad.append((a['t'],str(a['day']),'no SEC price nearby'))
out['top40_winners_confirmed_by_sec_price']=len(ok); out['top40_not_confirmed']=bad; print('top 40 winners: SEC price agrees at entry and exit',len(ok),'| not',bad)
v=np.array([a['gap']-a['cost'] for a in r]); o=np.argsort(-v); cr=np.array([dt.date(2020,3,1)<=a['day']<=dt.date(2020,4,30) for a in r]); out['march_april_2020']=dict(n=int(cr.sum()),per_trade_net=round(float(v[cr].mean()),4),rest_per_trade_net=round(float(v[~cr].mean()),4),rest=R.stats(r,X,lambda q:not dt.date(2020,3,1)<=q['day']<=dt.date(2020,4,30))); print('Mar-Apr 2020',cr.sum(),v[cr].mean(),'all other trades per trade',v[~cr].mean(),{k:out['march_april_2020']['rest'][k] for k in ('gap','net','p_net')})
x=pl.read_parquet(S+'buys.parquet'); E=clusters(x.filter(pl.col('fd')>=dt.date(2011,12,1))); no=[(c,d) for c,d in E if R.tick(c,d) is None and d.year<2023]; rng=np.random.default_rng(1); T=pl.read_parquet(S+'ftd.parquet',columns=['t','d']).with_columns(pl.col('t').str.replace_all(r'[^A-Z0-9]','').alias('k'),pl.col('d').dt.year().alias('y')).select('k','y').unique(); ft=set(T.iter_rows()); kind=collections.Counter(); ex=[]
for c,d in no:
    L=[k for q,k in R.SY.get(c,[]) if abs((q-d).days)<=400]; k=L[-1] if L else ''; z='no usable ticker written' if not k or k in('NONE','NA','NOTAPP') else ('ever in SEC volume file, not that day' if k in R.kj else ('traded but not a listed common stock in the SEC file' if (k,d.year) in ft else 'never seen trading')); kind[z]+=1; ex.append((k,str(d),z))
print('no listed ticker',len(no),dict(kind)); out['no_listed_ticker']=dict(kind); [print('  ',ex[i]) for i in rng.choice(len(ex),14,replace=False)]
print('--- decomposition'); base=R.univ; DM=R.LO*0
dolt=R.D and None if False else None
DD=np.maximum.accumulate(np.where(R.DO,np.arange(R.n)[:,None],-1),0).astype(np.int16)
def lim(i):
    o,lv,mo,c=base(i); return (o&(i-1-DD[i-1]<=5),lv,mo,c)
L,c=R.place(E); dec={}
R.univ=lim; R.cache.clear(); c1,r1,X1=R.evaluate(L,c,delays=(5,)); a=R.stats(r1,X1); on=[q for q in r1 if np.isfinite(q['open'])]; dec['DoltHub stocks only, buy at close']=a; print('DoltHub stocks only, close',{k:a[k] for k in ('n','gap','p_gross','per_trade_gross','open')},'same trades at close',round(float(np.mean([q['gap'] for q in on])),4))
B=R.blocks(on,range(len(on))); ov=np.array([q['open'] for q in on]); dec['DoltHub stocks only, buy at open (closest to cycle 6)']=dict(n=len(on),gap=round(float(np.mean([ov[b].mean() for b in B])),4)); print('DoltHub only, open, month average',dec['DoltHub stocks only, buy at open (closest to cycle 6)'])
R.univ=base; R.cache.clear(); m=[q for q in range(len(keep['all_code_P'][0])) if keep['all_code_P'][0][q]['dolt']]; a=R.stats(*keep['all_code_P'],lambda q:q['dolt']); dec['same events, comparison includes dead companies']=dict(n=a['n'],gap=a['gap']); print('DoltHub events vs all stocks',a['n'],a['gap'])
a=R.stats(*keep['all_code_P']); dec['all events and all stocks']=dict(n=a['n'],gap=a['gap']); a=R.stats(*keep['open_market']); dec['open-market buys only']=dict(n=a['n'],gap=a['gap']); a=a['net']; dec['after measured costs']=dict(gap=a); print(dec['all events and all stocks'],dec['open-market buys only'],a); out['decomposition']=dec; json.dump(out,open('results/cycle7_insider_checks.json','w'),indent=1,default=str)
