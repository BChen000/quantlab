import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, polars as pl, datetime as dt, json, csv, engine as e
R='/home/claude/work/ind/'; EP=dt.date(1970,1,1); HS=(21,63,126)
def load(f):
    o=[]
    for l in open(R+f):
        p=l.strip().split(' ')
        if len(p)<2: continue
        o.append((p[0],[EP+dt.timedelta(int(x)) for x in p[1:]]))
    return o
def nw(x,L=3):
    x=np.asarray(x,float); n=len(x); u=x-x.mean(); s=u@u/n
    for l in range(1,L+1): s+=2*(1-l/(L+1))*(u[l:]@u[:-l])/n
    return x.mean()/np.sqrt(s/n)
def matrices():
    p=pl.scan_parquet(e.PX).filter(pl.col('d')>=dt.date(2005,6,1)).select('t','d','open','close','adj_close','volume').collect()
    days=p.select('d').unique().sort('d')['d'].to_list(); c=p.group_by('d').len().sort('d'); good=set(c.filter(pl.col('len')>2000)['d'].to_list()); days=[d for d in days if d in good]
    di={d:i for i,d in enumerate(days)}; ts=sorted(p['t'].unique().to_list()); ti={t:i for i,t in enumerate(ts)}
    p=p.filter(pl.col('d').is_in(list(good))); a=p['d'].replace_strict(di,return_dtype=pl.Int32).to_numpy(); b=p['t'].replace_strict(ti,return_dtype=pl.Int32).to_numpy()
    O=np.full((len(days),len(ts)),np.nan,np.float32); C=O.copy(); V=O.copy(); A=O.copy()
    cl=p['close'].to_numpy(); ad=p['adj_close'].to_numpy(); O[a,b]=p['open'].to_numpy()*ad/cl; A[a,b]=ad; C[a,b]=cl; V[a,b]=cl*p['volume'].to_numpy()
    return days,ts,ti,O,A,C,V
if __name__=='__main__':
    days,ts,ti,O,A,C,V=matrices(); D=np.array(days,dtype='datetime64[D]'); bk=e.basket(); lb=np.cumprod([1+bk.get(d,0.0) for d in days]); rng=np.random.default_rng(5)
    from scipy.stats import norm
    ev={k:load(f'data/insider_{k}.txt') for k in ('I1','I2')}
    recent={}
    for k in ev:
        for t,ds in ev[k]:
            if t in ti: recent.setdefault(ti[t],[]).extend(np.datetime64(d) for d in ds)
    def univ(i):
        lo=max(0,i-60); v=np.nanmedian(V[lo:i],axis=0); c=C[i-1]; n=np.isfinite(V[lo:i]).sum(0)
        m=np.where(i>=127,A[i-1]/A[i-127]-1,np.nan) if i>=127 else np.full(len(ts),np.nan)
        ok=(c>=2)&(v>=2e5)&(v<=2e7)&(n>=50)&np.isfinite(m)&(m<10)&np.isfinite(O[i])
        return ok,np.log(np.where(v>0,v,np.nan)),m
    cache={}; res={}; out=[]
    import warnings; warnings.filterwarnings('ignore')
    for k in ev:
        rows=[]; cnt=dict(events=0,no_ticker=0,no_price=0,not_tradable=0,used=0)
        for t,ds in ev[k]:
            for d in ds:
                cnt['events']+=1
                if t.startswith('*'): cnt['no_ticker']+=1; continue
                if t not in ti: cnt['no_price']+=1; continue
                i=int(np.searchsorted(D,np.datetime64(d),side='right')); j=ti[t]
                if i<127 or i+21>=len(D) or not np.isfinite(C[i-1,j]): cnt['no_price']+=1; continue
                if i not in cache: cache[i]=univ(i)
                ok,lv,m=cache[i]
                if not ok[j]: cnt['not_tradable']+=1; continue
                q=ok.copy(); q[j]=False
                for jj,z in recent.items():
                    if q[jj] and any(D[i]-np.timedelta64(180,'D')<=y<D[i] for y in z): q[jj]=False
                w=np.where(q)[0]; dist=((lv[w]-lv[j])/lv[w].std())**2+((m[w]-m[j])/m[w].std())**2; c=w[np.argsort(dist)[:20]]
                r=dict(t=t,d=d,entry=days[i],mom=float(m[j]),dv=float(np.exp(lv[j])))
                for h in HS:
                    if i+h<len(D):
                        x=O[i+h,j]/O[i,j]-1; cc=O[i+h,c]/O[i,c]-1
                        if np.isfinite(x): r[f'r{h}']=float(x); r[f'x{h}']=float(x-np.nanmean(cc)); r[f'b{h}']=float(x-(lb[i+h]/lb[i]-1))
                rows.append(r); cnt['used']+=1
        def months(key,f=lambda r:True):
            g={}
            for r in rows:
                if key in r and f(r): g.setdefault((r['entry'].year,r['entry'].month),[]).append(r[key])
            o=[];hold=[]
            for a in sorted(g):
                hold+=g[a]
                if len(hold)>=3: o.append((a,float(np.mean(hold)),len(hold))); hold=[]
            return o
        def summ(key,f=lambda r:True):
            m=months(key,f)
            if len(m)<6: return dict(months=len(m))
            v=np.array([x[1] for x in m]); a=np.array([r[key] for r in rows if key in r and f(r)]); t=nw(v)
            return dict(n=len(a),months=len(v),mean_by_month=round(float(v.mean()),4),mean_event=round(float(a.mean()),4),median_event=round(float(np.median(a)),4),t_nw=round(float(t),2),p_one=round(float(1-norm.cdf(t)),5),hit=round(float((a>0).mean()),3),top_month_share=round(float(v.max()/v.sum()),3) if v.sum()>0 else None)
        res[k]=dict(count=cnt,primary=summ('x63'),basket=summ('b63'),h1_2006_2014=summ('x63',lambda r:r['entry'].year<=2014),h2_2015_2022=summ('x63',lambda r:r['entry'].year>2014),y2020_2022=summ('x63',lambda r:r['entry'].year>=2020),hold21=summ('x21'),hold126=summ('x126'),raw63=summ('r63'),by_year={y:round(float(np.mean([r['x63'] for r in rows if 'x63' in r and r['entry'].year==y])),3) for y in range(2006,2023) if any('x63' in r and r['entry'].year==y for r in rows)})
        for r in rows: out.append([k,r['t'],r['d'],r['entry'],round(r['mom'],3),int(r['dv'])]+[round(r[z],4) if z in r else None for z in ('r21','x21','r63','x63','b63','r126','x126')])
    json.dump(res,open(R+'results/cycle5.json','w'),indent=1)
    with open(R+'results/cycle5_rows.csv','w') as w:
        c=csv.writer(w); c.writerow('family,ticker,filed,entry,momentum126,dollar_volume,raw21,matched21,raw63,matched63,basket63,raw126,matched126'.split(',')); c.writerows(out)
    for k,v in res.items():
        print(k); [print('  ',a,b) for a,b in v.items()]
