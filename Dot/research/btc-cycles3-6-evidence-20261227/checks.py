import sys,pathlib,importlib.util,datetime as dt,math
import numpy as np
from decimal import Decimal as D
ROOT=pathlib.Path(__file__).resolve().parent.parent
def mod(name,folder):
 s=importlib.util.spec_from_file_location(name,ROOT/folder/'study.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
c=mod('study','btc-cycle3-liquidity-shock-20261227');sys.modules['study']=c
x=np.tile([100.,102.,98.,101.,100.],(300,1))
x[11,4]=0;x[12,4]=1
assert c.px(x,10)[2]==13
x[11:16,4]=0;assert c.px(x,10) is None
x[11:16,4]=100;x[131,0]=102.
s,v=c.trade(x,10,True)
expected=(D('102')*(1-D('.0002'))*(1-D('.001'))-D('100')*(1+D('.0002'))*(1+D('.001')))/D('100')*D('10000')
assert s=='closed' and abs(v[2]-float(expected))<1e-9
x[131:136,4]=0;assert c.trade(x,10,True)==('unresolved',None)
x=np.tile([100.,102.,98.,101.,100.],(300,1));x[20,4]=0;assert c.bar(x,50) is None
assert c.holm([.01,.07,.02])==[.03,.07,.04]
f=mod('flow','btc-cycle3-aggressor-absorption-20261227')
assert f.unique([1,2,2,3],0) and not f.unique([1,2,2,3],1)
assert f.clean([0,0,0,1],0,1) and not f.clean([0,0,0,1],0,2)
b=mod('blocks','btc-cycle5-block-arrival-20261227')
data={'alice':{},'bob':{}};h=100
for month in (2,3,7,8):
 t=int(dt.datetime(2025,month,10,tzinfo=dt.timezone.utc).timestamp()*1000)
 for k,off in enumerate((0,600000,2460000)):
  for node,diff in (('alice',0),('bob',1000)):data[node][h+k]={f'{h+k:064x}':t+off+diff}
 h+=10
ts,cov,allowed,meta=b.events(data);assert len(ts)==4
# Already known competing hash must fail, later conflicting observation cannot change prior signal.
key=102; t0=min(data['alice'][key].values());data['alice'][key]['f'*64]=t0-1000
assert len(b.events(data)[0])==3
data['alice'][key]['f'*64]=t0+600000;assert len(b.events(data)[0])==4
print('11 synthetic/independent Decimal checks passed: candle freshness, eligibility, cost, unresolved, Holm, receipt ties, gaps, two-node causal competing-hash timing.')
