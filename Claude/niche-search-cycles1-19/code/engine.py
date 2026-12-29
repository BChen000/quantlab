import datetime as dt, json, os
import numpy as np, polars as pl
from scipy.stats import rankdata
ROOT='/home/claude/work/ind/'; PX='/home/claude/work/px_to2022.parquet'
CUT=dt.date(2022,12,31)
def qidx(d): return d.year*4+(d.month-1)//3
def qend(i):
    y,q=divmod(i,4); m=q*3+3
    return dt.date(y,12,31) if m==12 else dt.date(y,m+1,1)-dt.timedelta(1)
def prices(names):
    p=pl.scan_parquet(PX).filter(pl.col('t').is_in(list(names))).sort('t','d').collect()
    assert p['d'].max()<=CUT
    out={}
    for t in names:
        x=p.filter(pl.col('t')==t)
        o=(x['open']*x['adj_close']/x['close']).to_numpy(); out[t]=(x['d'].to_list(),o)
    return out
def basket():
    f=ROOT+'data/basket.parquet'
    if os.path.exists(f):
        b=pl.read_parquet(f); return dict(zip(b['d'].to_list(),b['r'].to_list()))
    p=pl.scan_parquet(PX).filter(pl.col('d')>=dt.date(2003,1,1)).select('t','d','open','close','adj_close','volume').sort('t','d').with_columns(
        (pl.col('open')*pl.col('adj_close')/pl.col('close')).cast(pl.Float32).alias('ao'),
        (pl.col('close')*pl.col('volume')).cast(pl.Float32).alias('dv')).with_columns(
        pl.col('dv').rolling_median(60).over('t').alias('mdv'),
        (pl.col('ao')/pl.col('ao').shift(1).over('t')-1).alias('r'),
        pl.col('d').dt.month_start().alias('m')).collect()
    e=p.group_by('t','m').agg(pl.col('close').last(),pl.col('mdv').last()).filter((pl.col('close')>=3)&(pl.col('mdv')>=1e6)&(pl.col('mdv')<=2e7)).select('t',pl.col('m').dt.offset_by('1mo').alias('m'))
    b=p.join(e,on=['t','m'],how='inner').filter(pl.col('r').is_finite()&(pl.col('r').abs()<1)).group_by('d').agg(pl.col('r').mean(),pl.len().alias('n')).sort('d')
    b.write_parquet(f); return dict(zip(b['d'].to_list(),b['r'].to_list()))
def window(px,bk,avail,H):
    d,o=px; i=int(np.searchsorted(np.array(d,dtype='datetime64[D]'),np.datetime64(avail),side='right'))
    if i==0 or i+H>=len(d) or (d[i]-avail).days>10: return None
    r=o[i+H]/o[i]-1; b=1.0
    for k in range(i+1,i+H+1): b*=1+bk.get(d[k],0.0)
    return d[i],d[i+H],r,r-(b-1)
def sp(a,b):
    a=rankdata(a); b=rankdata(b); a=a-a.mean(); b=b-b.mean(); v=np.sqrt((a*a).sum()*(b*b).sum())
    return float((a*b).sum()/v) if v>0 else 0.0
def pooled(groups,seed=1,n=10000,minobs=12):
    g={k:v for k,v in groups.items() if len(v)>=minobs}
    if not g: return dict(n=0)
    rng=np.random.default_rng(seed); W=sum(len(v) for v in g.values()); T=0; P=np.zeros(n); C=np.zeros(n); each={}
    for k,v in g.items():
        a=rankdata([x[0] for x in v]); b=rankdata([x[1] for x in v]); a=a-a.mean(); b=b-b.mean(); s=np.sqrt((a*a).sum()*(b*b).sum()); m=len(v); w=m/W
        r=(a*b).sum()/s if s>0 else 0; each[k]=[m,round(float(r),3)]; T+=w*r
        if s>0:
            idx=np.argsort(rng.random((n,m)),axis=1); P+=w*(a[idx]@b)/s
            full=np.array([(np.roll(a,j)@b)/s for j in range(m)]); C+=w*full[rng.integers(1,m,n)]
    f=lambda D:(float((1+(D>=T-1e-12).sum())/(n+1)),float((1+(D<=T+1e-12).sum())/(n+1)),float((1+(abs(D)>=abs(T)-1e-12).sum())/(n+1)))
    pp,pc=f(P),f(C)
    return dict(n=W,names=each,rho=round(float(T),4),p_pos=pp[0],p_neg=pp[1],p_two=pp[2],circ_pos=pc[0],circ_two=pc[2])
def trades(rows,sign,cost=0.01):
    a=[x for x in rows if sign*x['s']>0]
    if not a: return dict(n=0)
    e=np.array([x['ex'] for x in a])-cost; al=np.array([x['ex'] for x in rows])-cost
    raw=np.array([x['r'] for x in a])-cost
    return dict(n=len(a),mean_net_excess=round(float(e.mean()),4),t=round(float(e.mean()/(e.std(ddof=1)/np.sqrt(len(e)))),2) if len(e)>2 else None,hit=round(float((e>0).mean()),3),mean_net_raw=round(float(raw.mean()),4),always_long_net_excess=round(float(al.mean()),4),n_all=len(al),top_share=round(float(e.max()/e.sum()),3) if e.sum()>0 else None)
def halves(rows,split=dt.date(2016,12,31)):
    o={}
    for k,f in (('to2016',lambda d:d<=split),('from2017',lambda d:d>split)):
        g={}
        for x in rows:
            if f(x['avail']): g.setdefault(x['t'],[]).append((x['s'],x['ex']))
        q=pooled(g,n=2000,minobs=8); o[k]=dict(n=q['n'],rho=q.get('rho'))
    return o
