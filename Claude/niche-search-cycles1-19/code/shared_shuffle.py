import pandas as pd, numpy as np, json
from scipy.stats import rankdata
R='/home/claude/work/ind/'; rng=np.random.default_rng(7)
d2=pd.read_csv(R+'results/cycle2_rows.csv'); d3=pd.read_csv(R+'results/cycle3_rows.csv'); d1=pd.read_csv(R+'results/cycle1_rows.csv')
import re,datetime as dt
def rev(f):
    o={}
    for l in open(R+f):
        p=l.split(); o[p[0]]={}
        for x in p[2:]:
            a,v=x.split(':'); q=(2000+int(a[:2]))*4+(int(a[2:4])-1)//3; o[p[0]][q]=int(v)
    return o
r3=rev('data/revenue_c3.txt'); sig=d2[d2.family=='E'].set_index('period').signal
k=[]
for t in ('SCI','MATW'):
    r=r3[t]
    for q,s in sig.items():
        q=int(q)
        if all(x in r for x in (q,q-1,q-4,q-5)): k.append((t,q,s,np.log(r[q]/r[q-4])-np.log(r[q-1]/r[q-5])))
k=pd.DataFrame(k,columns=['ticker','period','signal','y'])
def test(df,n=20000):
    df=df.dropna(); P=sorted(df.period.unique()); base=df.groupby('period').signal.first(); W=len(df); G=[(g.period.values,rankdata(g.y)) for _,g in df.groupby('ticker')]; idx={p:i for i,p in enumerate(P)}; s=base.loc[P].values
    G=[(np.array([idx[p] for p in per]),y-y.mean()) for per,y in G]
    def st(v):
        T=0
        for i,y in G:
            a=rankdata(v[i]); a=a-a.mean(); T+=len(y)/W*(a@y)/np.sqrt((a@a)*(y@y))
        return T
    t=st(s); D=np.array([st(rng.permutation(s)) for _ in range(n)]); C=np.array([st(np.roll(s,j)) for j in range(1,len(s))])
    return dict(n=W,quarters=len(P),rho=round(t,4),p_shared=round((1+(D>=t-1e-12).sum())/(n+1),5),p_shared_circular=round((1+(C>=t-1e-12).sum())/len(s),4))
o={'D business':test(d2[d2.family=='D'][['ticker','period','signal','revenue_measure']].rename(columns={'revenue_measure':'y'})),
'D return':test(d2[d2.family=='D'][['ticker','period','signal','excess_return']].rename(columns={'excess_return':'y'})),
'K business':test(k),'K return':test(d3[d3.family=='K'][['ticker','period','signal','excess_return']].rename(columns={'excess_return':'y'})),
'E business':test(d2[d2.family=='E'][['ticker','period','signal','revenue_measure']].rename(columns={'revenue_measure':'y'}))}
for a,b in o.items(): print(a,b)
def holm(p): 
    p=np.array(p); i=np.argsort(p); m=len(p); q=np.empty(m); q[i]=np.minimum(1,np.maximum.accumulate(p[i]*(m-np.arange(m)))); return q
T=pd.read_csv(R+'results/all_primary_tests.csv'); T['p_final']=T.p
for a,b in o.items():
    f,t=a.split(); T.loc[(T.family==f)&(T.test==t),'p_final']=max(b['p_shared'],float(T.loc[(T.family==f)&(T.test==t),'p'].iloc[0]))
T['holm_final']=holm(T.p_final); T['holm_final_with_dots_50']=holm(list(T.p_final)+[1.0]*50)[:len(T)]
T=T.sort_values('p_final'); T.to_csv(R+'results/all_primary_tests.csv',index=False); print(T[['family','test','n','rho','p','p_final','holm_final','holm_final_with_dots_50']].round(4).to_string())
json.dump(o,open(R+'results/shared_shuffle.json','w'),indent=1)
p=d2[d2.family=='D'].merge(d2[d2.family=='D'][['ticker','period']].drop_duplicates(),on=['ticker','period'])
for t,g in d2[(d2.family.isin(['D','E']))].dropna(subset=['revenue_measure']).groupby(['family','ticker']): print(t,len(g),'direction right',round((np.sign(g.signal)==np.sign(g.revenue_measure)).mean(),2),'up share',round((g.revenue_measure>0).mean(),2),'slope per 10%',round(np.polyfit(g.signal,g.revenue_measure,1)[0]*.0953,4))
