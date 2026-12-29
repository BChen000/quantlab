import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, engine as e, datetime as dt
rng=np.random.default_rng(0)
ps=[]
for i in range(200):
    g={k:list(zip(rng.normal(size=40),rng.normal(size=40))) for k in 'abcd'}; ps.append(e.pooled(g,seed=i,n=400)['p_pos'])
print('noise false positive rate at 5%:',np.mean(np.array(ps)<.05))
g={}
for k in 'abcd':
    s=rng.normal(size=40); g[k]=list(zip(s,.5*s+rng.normal(size=40)))
print('planted:',e.pooled(g)['rho'],e.pooled(g)['p_pos'])
bk=e.basket(); b=np.array(list(bk.values())); print('basket days',len(b),min(bk),max(bk),'annual',round(np.expm1(np.log1p(b).mean()*252),4))
px=e.prices(['RICK'])['RICK']; w=e.window(px,bk,dt.date(2019,3,31),30); print(w, px[0][px[0].index(w[0])-1])
print(e.window(px,bk,dt.date(2022,12,1),30))
