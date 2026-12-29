import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, json, collections
rng=np.random.default_rng(11); L=[]
for i in np.sort(rng.integers(400,R.n-70,4000)): ok=np.where(R.univ(int(i))[0])[0]; L.append((int(rng.choice(ok)),int(i),0,R.day[i]))
out={}; print('eligible stocks by year',{y:int(np.median([R.univ(i)[0].sum() for i in range(200,R.n-70,40) if R.day[i].year==y])) for y in range(2012,2023)})
c,r,X=R.evaluate(L,delays=(5,)); s=R.stats(r,X); out['fake']=s; print(c,R.TAG); print({k:s[k] for k in ('n','gap','p_gross','per_trade_gross','d5','open','cost')})
e=np.array([a['r'] for a in r]); g=np.array([a['gap'] for a in r]); print('raw return mean',round(e.mean(),4),'bench',round(np.mean([a['bench'] for a in r]),4),'sec-only share',round(1-np.mean([a['dolt'] for a in r]),3),'gap sec-only',round(g[[not a['dolt'] for a in r]].mean(),4),'gap dolthub',round(g[[a['dolt'] for a in r]].mean(),4),'std error',round(g.std()/len(g)**.5,4))
print('largest',[(a['t'],str(a['day']),round(a['r'],2)) for a in sorted(r,key=lambda a:-a['r'])[:12]]); print('smallest',[(a['t'],str(a['day']),round(a['r'],2)) for a in sorted(r,key=lambda a:a['r'])[:8]]); print('biggest comparison returns',np.sort(X.ravel())[::-1][:12].round(1))
i0=[a for a in range(len(r))]; plant=[dict(a,gap=a['gap']+.03) for a in r]; out['planted3pct']=R.stats(plant,X); print('planted +3%:',out['planted3pct']['gap'],out['planted3pct']['p_gross']); json.dump(out,open('results/cycle7_selftest.json','w'),indent=1,default=str)
