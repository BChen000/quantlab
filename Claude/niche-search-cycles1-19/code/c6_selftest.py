import sys; sys.path.insert(0,'/home/claude/work/ind/code')
from c6_run import *
rng=np.random.default_rng(3); C=[c for c in M]
fake=[(C[rng.integers(len(C))],days[int(rng.integers(150,n-70))]) for _ in range(9000)]
c,rows,XS=evaluate(fake,90); print('random events',c,stats(rows,XS,lambda d:True))
i,j=1500,ti['CSV'] if 'CSV' in ti else 0
print('manual check',use[j],days[i],days[i+63],'open',float(np.load(O+'mats.npz')['Op'][i,j]),float(np.load(O+'mats.npz')['Op'][i+63,j]),'return incl dividends',round(float(ret(i,63,np.array([j]))[0]),4))
gone=[(use[a],days[lastday[a]],float(FR[lastday[a],a])) for a in range(m) if 0<lastday[a]<n-30][:5]; print('stopped trading:',sum(0<x<n-30 for x in lastday),'examples',gone)
