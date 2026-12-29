import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, pandas as pd, csv, json, datetime as dt, warnings; warnings.filterwarnings('ignore')
from cycle5 import matrices, nw
import engine as e
R='/home/claude/work/ind/'; days,ts,ti,O,A,C,V=matrices(); bk=e.basket(); low=set()
for x in open(R+'data/insider_I1_under2.txt').read().strip().split(';'):
    p=x.split(',')
    for v in p[1:]: low.add((p[0],str(dt.date(1970,1,1)+dt.timedelta(int(v)+13000))))
rows=[r for r in csv.DictReader(open(R+'results/cycle5_rows.csv')) if r['family']=='I1' and r['raw63'] and (r['ticker'],r['filed']) not in low]
n=len(days); out={}
for cost in (0.0,.005,.01):
    S=np.zeros(n); N=np.zeros(n)
    for r in rows:
        i=days.index(dt.date.fromisoformat(r['entry'])); j=ti[r['ticker']]; o=O[i:i+64,j].astype(float); o=pd.Series(o).ffill().values; q=o[1:]/o[:-1]-1; q[0]-=cost; q[-1]-=cost
        S[i+1:i+64]+=q; N[i+1:i+64]+=1
    d=pd.Series(np.where(N>=5,S/np.maximum(N,1),np.nan),index=pd.to_datetime(days)); b=pd.Series([bk.get(x,0) for x in days],index=pd.to_datetime(days)); d=d[d.index>='2006-06-01']; b=b[d.index]; k=d.notna(); d=d[k]; b=b[k]
    m=(1+d).resample('ME').prod()-1; mb=(1+b).resample('ME').prod()-1; x=m-mb; y=len(d)/252; c=(1+d).cumprod(); cb=(1+b).cumprod()
    out[f'cost {cost:.1%} per side']=dict(yearly=round(float(c.iloc[-1]**(1/y)-1),4),basket_yearly=round(float(cb.iloc[-1]**(1/y)-1),4),monthly_gap=round(float(x.mean()),4),t=round(float(nw(x.values)),2),worst_drop=round(float((c/c.cummax()-1).min()),3),basket_worst_drop=round(float((cb/cb.cummax()-1).min()),3),months_ahead=round(float((x>0).mean()),3),avg_positions=round(float(N[N>0].mean()),1))
    if cost==.005: yr=((1+m).groupby(m.index.year).prod()-(1+mb).groupby(mb.index.year).prod()).round(3).to_dict()
out['gap_by_year_at_0.5%']=yr; json.dump(out,open(R+'results/cycle5_portfolio.json','w'),indent=1)
for k,v in out.items(): print(k,v)
