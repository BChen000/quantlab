import numpy as np, pickle, json, datetime as dt
z=np.load('/home/claude/work/dolt/grid7.npz'); MV,Cl,Vo,FP,Hi,Lo=(z[k] for k in ('MV','Cl','Vo','FP','Hi','Lo')); day,keys,cu=pickle.load(open('/home/claude/work/dolt/grid7.pkl','rb')); yr=np.array([d.year for d in day]); res={}
live=np.isfinite(MV)
for lag in (0,1,2,3):
    a=FP[lag:]; b=Cl[:len(Cl)-lag]; g=np.isfinite(a)&np.isfinite(b)&live[:len(Cl)-lag]&(b>0); r=np.abs(a[g]/b[g]-1); res[f'offset{lag}']=dict(pairs=int(g.sum()),same_to_a_cent=round(float((np.abs(a[g]-b[g])<.0101).mean()),4),within_1pct=round(float((r<.01).mean()),4),off_over_20pct=round(float((r>.2).mean()),4)); print(lag,res[f'offset{lag}'])
P=np.full_like(FP,np.nan); P[:-1]=FP[1:]
g=np.isfinite(P)&np.isfinite(Cl)&live&(Cl>0); R=np.where(g,P/np.where(g,Cl,1),np.nan)
res['by_year']={}
for y in range(2012,2023):
    w=yr==y; r=R[w]; r=r[np.isfinite(r)]; st=live[w].any(0); nd=np.isfinite(Cl[w]).any(0); fd=np.isfinite(P[w]).sum(0)
    res['by_year'][y]=dict(listed=int(st.sum()),missing_in_dolthub=int((st&~nd).sum()),of_those_with_sec_prices=int((st&~nd&(fd>=5)).sum()),within1pct=round(float((np.abs(r-1)<.01).mean()),4),off20=round(float((np.abs(r-1)>.2).mean()),4)); print(y,res['by_year'][y])
nb=np.isfinite(R).sum(0); bad=(np.abs(R-1)>.2).sum(0); w=np.where((nb>=20)&(bad/np.maximum(nb,1)>.05))[0]; res['tickers_often_different']=[int(len(w)),int((nb>=20).sum())]; print('tickers off by 20%+ on over 5% of days',len(w),'of',(nb>=20).sum(),[ (keys[j],round(float(np.nanmedian(R[:,j])),3)) for j in w[:12]])
q=live&np.isfinite(Vo)&(Vo>0)&(MV>0)
for y in (2012,2015,2018,2020,2022): w=q&(yr==y)[:,None]; print(y,'total/exchange volume median',round(float(np.median(Vo[w]/MV[w])),2))
c=live.sum(); hp=(live&np.isfinite(Cl)).sum(); 
F=np.zeros_like(live); last=np.full(live.shape[1],-99)
for i in range(len(day)): last=np.where(np.isfinite(Cl[i])|np.isfinite(P[i]),i,last); F[i]=i-last<=5
res['coverage']=dict(stock_days=int(c),dolthub_close=round(float(hp/c),4),close_or_sec_within5days=round(float((live&F).sum()/c),4)); print(res['coverage']); json.dump(res,open('results/cycle7_price_check.json','w'),indent=1)
