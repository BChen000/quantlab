import polars as pl, numpy as np, json, datetime as dt
x=(pl.scan_parquet('/home/claude/work/px_to2022.parquet').select('t','d','close','adj_close','volume').sort('t','d').with_columns((pl.col('adj_close')/pl.col('adj_close').shift(1).over('t')-1).alias('r'),(pl.col('close')*pl.col('volume')).shift(1).over('t').alias('v'),pl.col('close').shift(1).over('t').alias('p')).filter((pl.col('p')>=2)&(pl.col('v')>=2e5)&(pl.col('v')<=2e7)&(pl.col('r').is_finite())).group_by('d').agg(pl.col('r').clip(-.5,.5).mean().alias('b')).sort('d').collect(engine='streaming'))
c=pl.scan_parquet('/home/claude/work/px_to2022.parquet').filter(pl.col('t')=='CALM').select('d','adj_close','close').sort('d').collect().join(x,on='d'); D=c['d'].to_list(); a=c['adj_close'].to_numpy(); r=np.r_[0,a[1:]/a[:-1]-1]; b=c['b'].to_numpy(); print('biggest days',[(str(D[i]),round(float(r[i]),3)) for i in np.argsort(-abs(r))[:5]])
E=json.load(open('/home/claude/sec/ppi.json'))['WPU017107']; P={dt.date.fromisoformat(k):v for k,v in E}
def sh(m,k): y=m.year*12+m.month-1+k; return dt.date(y//12,y%12+1,1)
def push(m): return np.log(P[m]/P[sh(m,-3)])-np.log(P[sh(m,-12)]/P[sh(m,-15)])
n=len(D); beta=np.full(n,1.)
for i in range(127,n): X=b[i-126:i]; beta[i]=np.cov(r[i-126:i],X)[0,1]/X.var(ddof=1)
h=r-beta*b; last={}
for i,d in enumerate(D): last[(d.year,d.month)]=i
def sig(lag):
    s=np.zeros(n); f=np.zeros(n); K=sorted(last)
    for u,v in zip(K[:-1],K[1:]):
        m=sh(dt.date(u[0],u[1],1),-lag)
        if m in P and sh(m,-15) in P: s[last[u]+1:last[v]+1]=np.sign(push(m)); f[last[u]+1]=1
    return s,f
def nw(y,L=10):
    e=y-y.mean(); v=(e@e)/len(y)
    for l in range(1,L+1): v+=2*(1-l/(L+1))*(e[l:]@e[:-l])/len(y)
    return float(np.sqrt(v/len(y))*252)
s,_=sig(1); i0=127; S=s[i0:]; H=h[i0:]; g=S*H; tc=np.abs(np.diff(S,prepend=0))*.0015; N=g-tc; mo=[last[k] for k in sorted(last) if last[k]>=i0]
from statistics import NormalDist as ND
ms=np.array([S[k-i0] for k in mo]); mh=np.array([H[(mo[q-1] if q else i0-1)-i0+1:mo[q]-i0+1].sum() for q in range(len(mo))]); T=(ms*mh).sum(); sf=[(np.roll(ms,k)*mh).sum() for k in range(12,len(mo)-12)]; se=nw(N); y=N.mean()*252; Y=np.array([d.year for d in D[i0:]])
o=dict(months=len(mo),long_share=(S>0).mean(),gross=g.mean()*252,net=y,noise=se,z=y/se,p_nw=1-ND().cdf(y/se),p_shift=(1+sum(q>=T for q in sf))/(1+len(sf)),net_2003_2011=N[Y<=2011].mean()*252,net_2012_2022=N[Y>=2012].mean()*252,calm_vs_basket_always_long=H.mean()*252,when_eggs_up=H[S>0].mean()*252,when_eggs_down=H[S<0].mean()*252,smallest_edge_80pct=(1.645+.8416)*se,flips_per_year=(np.abs(np.diff(S))>0).sum()/len(S)*252)
o['p']=max(o['p_nw'],o['p_shift']); s0,_=sig(-1+1); z=s0[i0:]*H; o['one_month_early_before_it_is_public']=dict(year=z.mean()*252,z=z.mean()*252/nw(z)); o={k:(round(float(v),4) if not isinstance(v,dict) else {a:round(float(q),4) for a,q in v.items()}) for k,v in o.items()}
e=[(k,push(sh(dt.date(k[0],k[1],1),0))) for k in sorted(last) if sh(dt.date(k[0],k[1],1),-15) in P and sh(dt.date(k[0],k[1],1),0) in P]; mr={k:H[max(0,last[q]-i0+1):last[k]-i0+1].sum() for q,k in zip(sorted(last)[:-1],sorted(last)[1:]) if last[k]>=i0}; u=[(v,mr[k]) for k,v in e if k in mr]; u=np.array(u); o['corr_push_with_same_month_return']=round(float(np.corrcoef(u.T)[0,1]),3); json.dump(o,open('results/cycle15_eggs.json','w'),indent=1); [print(k,v) for k,v in o.items()]
