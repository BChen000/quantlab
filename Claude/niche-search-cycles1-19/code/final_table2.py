import pandas as pd, numpy as np, json
R='/home/claude/work/ind/results/'
T=pd.read_csv(R+'all_primary_tests.csv')[['family','test','n','rho','p','p_final']]; T=T[~T.family.isin(['I1','I2'])]
c=json.load(open(R+'cycle5.json')); pl=json.load(open(R+'cycle5_placebo.json'))
T=pd.concat([T,pd.DataFrame([dict(family='I1',test='return',n=2051,p=c['I1']['primary']['p_one'],p_final=pl['p']),dict(family='I2',test='return',n=c['I2']['primary']['n'],p=c['I2']['primary']['p_one'],p_final=c['I2']['primary']['p_one'])])])
def holm(p,x=0):
    p=np.array(p); i=np.argsort(p); m=len(p)+x; q=np.empty(len(p)); q[i]=np.minimum(1,np.maximum.accumulate(p[i]*(m-np.arange(len(p))))); return q
T['holm_as_frozen']=holm(T.p); T['holm_strict']=holm(T.p_final); T['holm_strict_with_dots_50']=holm(T.p_final,50); T=T.sort_values('p_final'); T.to_csv(R+'all_primary_tests.csv',index=False); print(len(T)); print(T.head(5).round(4).to_string(index=False))
