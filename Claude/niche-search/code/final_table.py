import pandas as pd, numpy as np, json
R='/home/claude/work/ind/results/'
T=pd.read_csv(R+'all_primary_tests.csv')[['family','test','n','rho','p','p_final']]
c=json.load(open(R+'cycle4.json')); b=json.load(open(R+'cycle4_business.json'))
T=pd.concat([T,pd.DataFrame([dict(family='B2',test='return',n=c['ret']['n'],rho=c['ret']['rho'],p=c['ret']['p_pos'],p_final=c['ret']['p_pos']),dict(family='B2',test='business',n=b['primary']['n'],rho=b['primary']['rho'],p=b['primary']['p_pos'],p_final=b['checks']['across_companies_within_quarter']['p_pos'])])])
def holm(p,extra=0):
    p=np.array(p); i=np.argsort(p); m=len(p)+extra; q=np.empty(len(p)); q[i]=np.minimum(1,np.maximum.accumulate(p[i]*(m-np.arange(len(p))))); return q
T['holm_as_frozen']=holm(T.p); T['holm_strict']=holm(T.p_final); T['holm_strict_with_dots_50']=holm(T.p_final,50)
T=T.sort_values(['test','p_final']); T.to_csv(R+'all_primary_tests.csv',index=False); print(T.round(4).to_string(index=False))
