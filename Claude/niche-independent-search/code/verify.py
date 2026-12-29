import pandas as pd, numpy as np, json
from scipy.stats import spearmanr, norm
R='/home/claude/work/ind/'; rng=np.random.default_rng(99)
px=pd.read_parquet('/home/claude/work/px_to2022.parquet',columns=['t','d','open','close','adj_close']); px['d']=pd.to_datetime(px['d']); assert px['d'].max()<pd.Timestamp('2023-01-01')
N='RICK CORT ACAD SUPN VNDA PCRX STAA LMAT TNDM GKOS PLOW CMP CSV PBT SJT SBR SCI MATW'.split()
px=px[px.t.isin(N)].copy(); px['o']=px.open*px.adj_close/px.close; O={t:g.set_index('d').o.sort_index() for t,g in px.groupby('t')}
b=pd.read_parquet(R+'data/basket.parquet'); b['d']=pd.to_datetime(b['d']); lb=(1+b.set_index('d').r).cumprod()
rows=pd.concat([pd.read_csv(R+f'results/cycle{i}_rows.csv').rename(columns={'event_or_available':'available'}) for i in (1,2,3)])
bad=0;n=0;big=[]
for f,H in (('A',30),('B',30),('C',30),('D',30),('E',30),('H',30),('L',30),('K',30),('F',20)):
    for r in rows[(rows.family==f)&rows.excess_return.notna()].itertuples():
        if r.ticker not in O: continue
        s=O[r.ticker]; a=s[s.index>pd.Timestamp(r.available)]; x=a.iloc[H]/a.iloc[0]-1; e0,e1=a.index[0],a.index[H]
        bb=lb[lb.index<=e1].iloc[-1]/lb[lb.index<=e0].iloc[-1]-1; n+=1
        if abs(x-bb-r.excess_return)>2e-3: bad+=1
        if abs(x)>.6: big.append((f,r.ticker,str(e0.date()),round(x,2)))
print('windows recomputed',n,'mismatches',bad); print('moves over 60%:',big)
def rho(df,s,y,mn=12):
    T=0;W=0
    for t,g in df.dropna(subset=[s,y]).groupby('ticker'):
        if len(g)>=mn: T+=len(g)*spearmanr(g[s],g[y])[0]; W+=len(g)
    return round(T/W,4),W
for f in 'ABCDEFHJLK': print(f,'return',rho(rows[rows.family==f],'signal','excess_return'))
c1=rows[rows.family.isin(list('ABC'))].copy(); c1['s2']=c1.signal_business
for f in 'ABC': print(f,'business',rho(c1[c1.family==f],'s2','revenue_growth_change'))
for f in 'DEH': print(f,'business',rho(rows[rows.family==f],'signal','revenue_measure'))
J=[json.load(open(R+f'results/cycle{i}.json')) for i in (1,2,3)]; A={}
for j in J: A.update({k:v for k,v in j.items() if k not in('M1','M2')})
T=[]
for k,v in A.items():
    T.append((k,'return',v['ret']['n'],v['ret'].get('rho'),v['ret']['p_two'] if k=='B' else v['ret']['p_pos']))
    if 'biz' in v: T.append((k,'business',v['biz']['n'],v['biz']['rho'],v['biz']['p_two'] if k=='B' else v['biz']['p_pos']))
T=pd.DataFrame(T,columns=['family','test','n','rho','p']).sort_values('p').reset_index(drop=True); m=len(T)
T['holm']=np.minimum(1,np.maximum.accumulate(T.p*(m-np.arange(m)))); T['holm_with_dots_50']=np.minimum(1,np.maximum.accumulate(T.p*(m+50-np.arange(m))))
T['bh_q']=np.minimum(1,np.minimum.accumulate((T.p*m/(np.arange(m)+1))[::-1])[::-1])
T['smallest_rho_80pct_power']=((norm.ppf(.95)+norm.ppf(.8))/np.sqrt(T.n-1)).round(2)
T.to_csv(R+'results/all_primary_tests.csv',index=False); print(T.round(4).to_string())
RR=T[T.test=='return']; print('return tests',len(RR),'smallest p',RR.p.min(),'chance of a p this small or smaller under pure noise',round(1-(1-RR.p.min())**len(RR),3))
