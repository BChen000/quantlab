import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, pickle, json
S='/home/claude/sec/'; N={31:'Insider cluster buys',32:'Double earnings surprise',36:'Unchanged reports',39:'Cash earners',41:'Company buyback offers'}; out={}
for k,nm in N.items():
    r,X=pickle.load(open(S+'keep7.pkl','rb'))['open_market'] if k==31 else pickle.load(open(S+f'score8_{k}.pkl','rb')); I=range(len(r)); B=R.blocks(r,I); mean=lambda v:np.array([np.nanmean(v[b]) for b in B]); rng=np.random.default_rng(7); K=X.shape[1]; S0=X.sum(1); nu=np.array([mean((lambda p:p-(S0-p)/(K-1))(X[np.arange(len(X)),rng.integers(0,K,len(X))])).mean() for _ in range(2000)]); sd=nu.std()
    pw=lambda e,z:float((nu+e>z*sd).mean()); out[nm]=dict(trades=len(r),noise=round(float(sd),4),needed_loose_63d=round(1.645*sd,4),needed_strict_63d=round(3.07*sd,4),needed_loose_year=round(1.645*sd*4,3),needed_strict_year=round(3.07*sd*4,3),chance_to_see_a_real_4pct_year_edge_loose=round(pw(.01,1.645),2),strict=round(pw(.01,3.07),3),chance_to_see_12pct_year_loose=round(pw(.03,1.645),2)); print(nm,out[nm])
from math import erf
c=json.load(open('results/cycle8.json')); P=[json.load(open('results/cycle7_insider.json'))['open_market']['p_net']]+[c[str(k)]['p_net'] for k in range(32,44)]+[json.load(open('results/cycle9.json'))['p_net']]
from statistics import NormalDist as ND
z=[ND().inv_cdf(1-min(max(p,.0005),.9995)) for p in P]; out['all_14_together']=dict(z=round(sum(z)/len(z)**.5,2),p=round(1-ND().cdf(sum(z)/len(z)**.5),2)); print(out['all_14_together']); json.dump(out,open('results/cycle12_power.json','w'),indent=1)
