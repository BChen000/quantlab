import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, polars as pl, json, datetime as dt, pickle
from c7_events import clusters
S='/home/claude/sec/'; x=pl.read_parquet(S+'buys.parquet').filter(pl.col('fd')>=dt.date(2011,6,1)).with_row_index('id'); day0=np.datetime64
u=x.select('cik','fd').unique(); jm={(c,d):R.tick(c,d) for c,d in u.iter_rows()}
jj=np.array([(-1 if (v:=jm[(c,d)]) is None else v) for c,d in x.select('cik','fd').iter_rows()]); td=x['td'].to_numpy().astype('datetime64[D]'); ii=np.clip(np.searchsorted(R.D,td),0,R.n-1); ex=(jj>=0)&(R.D[ii]==td); p=x['p'].to_numpy(); lo=np.where(ex,R.Lo[ii,jj],np.nan); hi=np.where(ex,R.Hi[ii,jj],np.nan); known=np.isfinite(lo)&np.isfinite(hi)&(lo>0)
out_=known&((p<lo*.99)|(p>hi*1.01)); cl=np.where(ex,R.PX[ii,jj],np.nan); kc=np.isfinite(cl)&~known; rel=np.abs(p/cl-1); x=x.with_columns(pl.Series('outside',out_),pl.Series('known',known))
g=x.group_by('cik','td',pl.col('p').round(2).alias('pr')).agg(pl.col('own').n_unique().alias('no')); x=x.with_columns(pl.col('p').round(2).alias('pr')).join(g,on=['cik','td','pr'],how='left').with_columns((pl.col('no')>=3).fill_null(False).alias('same')).sort('id')
NAR='(?i)private placement|privately|offering|underwrit|subscription|subscrib|directed share|\\bIPO\\b|from the (issuer|company)|securities purchase agreement|stock purchase agreement'
x=x.with_columns(pl.col('fn').fill_null('').str.contains(NAR).alias('narrow')); y=x.filter(pl.col('fd')<=dt.date(2022,9,30))
chk=dict(purchases=y.height,with_known_range=int(y['known'].sum()),inside_range_within_1pct=round(1-float(y.filter('known')['outside'].mean()),4),footnote=int(y['foot'].sum()),narrow_footnote=int(y['narrow'].sum()),outside_range=int(y['outside'].sum()),same_price_group=int(y['same'].sum()),dropped_any=int((y['foot']|y['outside']|y['same']).sum()),sec_close_only_checked=int(kc.sum()),sec_close_only_within_5pct=round(float((rel[kc]<.05).mean()),4)); print(chk)
drop=pl.col('foot')|pl.col('outside')|pl.col('same'); V=dict(all_code_P=x,open_market=x.filter(~drop),no_footnote=x.filter(~pl.col('foot')),in_range=x.filter(~pl.col('outside')),no_same_price=x.filter(~pl.col('same')),narrow_filter=x.filter(~(pl.col('narrow')|pl.col('outside')|pl.col('same'))))
E={k:clusters(v) for k,v in V.items()}; om={}
for c,d in E['open_market']: om.setdefault(c,[]).append(d)
E['removed_only']=[(c,d) for c,d in E['all_code_P'] if not any(abs((d-q).days)<=180 for q in om.get(c,[]))]
res=dict(purchase_check=chk); keep={}
for k in (['open_market'] if 'up' in sys.argv else ['open_market','all_code_P','no_footnote','in_range','no_same_price','narrow_filter','removed_only']):
    for t in R.TAG: R.TAG[t]=0
    L,c=R.place(E[k]); c,r,X=R.evaluate(L,c,delays=(1,2,3,5,10) if k in ('open_market','all_code_P') else ()); keep[k]=(r,X); a=R.stats(r,X); a['counts']=c; a['exits']=dict(R.TAG); res[k]=a
    if k in ('open_market','all_code_P'): a['y2012_2017']=R.stats(r,X,lambda q:q['day'].year<2018); a['y2018_2022']=R.stats(r,X,lambda q:q['day'].year>=2018); a['clean_2019_2022']=R.stats(r,X,lambda q:q['day'].year>=2019); a['sec_only_prices']=R.stats(r,X,lambda q:not q['dolt']); a['dolthub_prices']=R.stats(r,X,lambda q:q['dolt'])
    print('\n==',k,{q:v for q,v in a.items() if not q.startswith(('y2','clean','sec_','dolthub'))},flush=True)
    for q in ('y2012_2017','y2018_2022','clean_2019_2022','sec_only_prices','dolthub_prices'):
        if q in a: print('  ',q,{w:a[q].get(w) for w in ('n','gap','p_gross','net','p_net','median_net','net_without_best1','d5')})
fn='results/cycle7_insider_upper.json' if 'up' in sys.argv else 'results/cycle7_insider.json'; json.dump(res,open(fn,'w'),indent=1,default=str)
if 'up' not in sys.argv: pickle.dump(keep,open(S+'keep7.pkl','wb')); pl.DataFrame([{k:v for k,v in a.items() if k not in('j','i')} for a in keep['open_market'][0]]).write_csv('results/cycle7_insider_trades.csv')
