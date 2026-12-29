import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, json, datetime as dt, re, polars as pl
F=json.load(open('/home/claude/sec/toi_final_hand.json')); M=json.load(open('/home/claude/sec/toia_map.json')); rows=[];X=[];why={}
def bump(k): why[k]=why.get(k,0)+1
base=R.univ; last=dt.date(2022,12,16)
for o in sorted(F,key=lambda o:o['filed']):
    if o['name'].startswith('SLM Corp'): o['final']=None
    d=dt.date.fromisoformat(o['filed']); 
    if d>dt.date(2022,9,30): bump('filed after 2022-09-30'); continue
    if o.get('skip'): bump(o['skip']); continue
    hi=o['hi'] or o['fixed']; lo=o['lo'] or o['fixed']; j=R.tick(o['cik'],d); i=int(np.searchsorted(R.D,np.datetime64(d),side='right'))
    if j is None: bump('no ticker'); continue
    e0=int(R.NO[i,j]); 
    if e0-i>5: bump('no entry price'); continue
    p=float(R.PX[e0,j])
    if not p<hi: bump('price already at or above the top offer'); continue
    x=o['expires']; q=None
    if x:
        try: q=dt.datetime.strptime(x.title(),'%B %d, %Y').date()
        except ValueError: pass
    if q is None or not d+dt.timedelta(15)<=q<=d+dt.timedelta(120): q=d+dt.timedelta(29)
    ia=int(np.searchsorted(R.D,np.datetime64(q),side='right')); am=[dt.date.fromisoformat(a) for a,_ in M[o['acc']]]
    if o['final_date'] and not o.get('hand'): ia=max(ia,int(np.searchsorted(R.D,np.datetime64(dt.date.fromisoformat(o['final_date'])))))
    elif am: 
        z=[a for a in am if q-dt.timedelta(3)<=a<=q+dt.timedelta(30)]
        if z: ia=max(ia,int(np.searchsorted(R.D,np.datetime64(max(z)),side='right')))
    if ia>=R.n: bump('ends after 2022'); continue
    mkt=float(R.PX[R.LO[ia,j],j])
    f=o['final']; pay=f if f is not None else mkt; kind='paid by the company' if f is not None else ('withdrawn, sold at market' if o.get('withdrawn') else 'final price not found, sold at market'); r=pay/p-1
    ok,lv,mo,px=base(e0); v=np.nanmedian(R.DV[e0-60:e0,j]); a0=int(R.LO[e0-127,j]); m0=float(R.A[max(int(R.LO[e0-1,j]),0),j]/R.A[a0,j]-1) if a0>=0 else 0.
    w=np.where(ok&(np.arange(R.m)!=j))[0]; l=np.log(max(v,1e4)) if np.isfinite(v) else np.nanmedian(lv[w]); m0=m0 if np.isfinite(m0) else 0.; e=((lv[w]-l)/np.nanstd(lv[w]))**2+((mo[w]-m0)/np.std(mo[w]))**2; k=w[np.argpartition(e,20)[:21]]; h=max(1,ia-e0); b=np.array([R.one(e0,h,int(a)) for a in k]); b=np.where(np.isfinite(b),b,np.nanmean(b))
    vol=R.vol(e0,j); B=R.cost['b']; c=float(np.clip(np.exp(B[0]+B[1]*np.log(p)+B[2]*l+B[3]*np.log(vol)),.0005,.15))/2
    rows.append(dict(name=o['name'],ticker=R.keys[j],filed=str(d),day=R.day[e0],end=str(R.day[ia]),days=h,entry=round(p,4),lo=lo,hi=hi,final=f,market_after=round(mkt,4),kind=kind,r=r,bench=float(b[:20].mean()),gap=float(r-b[:20].mean()),cost=c,cost75=c,below_lowest=bool(p<lo),dollars=99*(pay-p),outlay=99*p,dv=float(np.exp(l)))); X.append(b); bump(kind)
X=np.array(X); a=R.stats(rows,X); T=[q['gap']-q['cost'] for q in rows]; s=sorted(T)[::-1]; a['net_without_best2_trades']=round(float(np.mean(s[2:])),4); out=dict(name='Small-holder priority in buyback offers',counts=why,**a)
for nm,f in (('y2012_2017',lambda q:q['day'].year<2018),('y2018_2022',lambda q:q['day'].year>=2018),('below_lowest_price',lambda q:q['below_lowest']),('not_below_lowest',lambda q:not q['below_lowest']),('without_mar_apr_2020',lambda q:not dt.date(2020,2,1)<=q['day']<=dt.date(2020,4,30)),('paid_by_company',lambda q:q['final'] is not None)): out[nm]=R.stats(rows,X,f)
raw=np.array([q['r']-q['cost'] for q in rows]); yrs=(rows[-1]['day']-rows[0]['day']).days/365.25; D=np.array([q['dollars']-q['cost']*q['outlay'] for q in rows]); out['simple']=dict(mean_return_after_spread=round(float(raw.mean()),4),median=round(float(np.median(raw)),4),wins=round(float((raw>0).mean()),3),worst=[(q['ticker'],q['filed'],round(q['r'],3),q['kind']) for q in sorted(rows,key=lambda q:q['r'])[:6]],best=[(q['ticker'],q['filed'],round(q['r'],3),q['kind']) for q in sorted(rows,key=lambda q:-q['r'])[:6]],avg_days=round(float(np.mean([q['days'] for q in rows])),1),per_year=round(len(rows)/yrs,1),dollars_per_offer=round(float(D.mean()),2),dollars_per_year=round(float(D.sum()/yrs),0),dollars_per_year_with_39_fee=round(float((D-39).sum()/yrs),0),avg_outlay=round(float(np.mean([q['outlay'] for q in rows])),0),max_outlay=round(float(max(q['outlay'] for q in rows)),0))
b=[q for q in rows if q['below_lowest']]
if b: db=np.array([q['dollars']-q['cost']*q['outlay'] for q in b]); out['simple_below_lowest']=dict(n=len(b),mean=round(float(np.mean([q['r']-q['cost'] for q in b])),4),wins=round(float(np.mean([q['r']>q['cost'] for q in b])),3),dollars_per_year=round(float(db.sum()/yrs),0))
json.dump(out,open('results/cycle9.json','w'),indent=1,default=str); pl.DataFrame([{k:(str(v) if isinstance(v,dt.date) else v) for k,v in q.items()} for q in rows]).write_csv('results/cycle9_offers.csv')
print(why); print({k:out[k] for k in ('n','gap','p_gross','cost','net','p_net','median_net','win_rate','net_without_best1','net_without_best2_trades')}); print(out['simple']); print(out.get('simple_below_lowest'))
for k in ('y2012_2017','y2018_2022','below_lowest_price','not_below_lowest','without_mar_apr_2020','paid_by_company'): print(k,{q:out[k].get(q) for q in ('n','gap','net','p_net','median_net','win_rate')})
