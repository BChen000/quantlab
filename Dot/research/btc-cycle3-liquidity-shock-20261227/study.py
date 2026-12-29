import csv,hashlib,json,math,statistics as st,datetime as dt,collections
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent.parent
FILE=ROOT/'btc-cycle2-bitstamp-2025-shen/bitstamp-updates.csv'
HASH='f17f02f381f7cbbfed3047ce62bb9ce74eb53d39ec6635a38bc30ccde9483de6'
FIRST=dt.date(2025,1,8); LAST=dt.date(2025,12,31);D=(LAST-FIRST).days+1
N=D*1440; START=int(dt.datetime(2025,1,8,tzinfo=dt.timezone.utc).timestamp());FEES=(0,2.5,10,38,80)
def load():
 assert hashlib.sha256(FILE.read_bytes()).hexdigest()==HASH
 x=np.full((N,5),np.nan);prev=-1
 with FILE.open() as f:
  for r in csv.DictReader(f):
   t=int(r['timestamp'])
   if not START<=t<START+N*60:continue
   assert t>prev and (t-START)%60==0;prev=t
   o,h,l,c,v=map(float,[r[k] for k in ('open','high','low','close','volume')])
   assert np.isfinite([o,h,l,c,v]).all() and 0<l<=min(o,c)<=max(o,c)<=h and v>=0
   x[(t-START)//60]=(o,h,l,c,v)
 assert np.isfinite(x).all()
 return x
def bar(x,t):
 z=x[t-30:t];v=z[:,4]; valid=v>0
 if len(z)!=30 or valid.sum()<25 or not valid[0] or not valid[-1]:return None
 o=z[0,0];c=z[-1,3];l=z[valid,2].min();return o,c,l,v.sum()
def signals(x,t):
 b=bar(x,t);hist=[bar(x,t-1440*i) for i in range(1,21)]
 hist=[z[3] for z in hist if z is not None]
 if b is None or len(hist)<17:return None
 o,c,l,v=b;m=st.median(hist)
 shock=math.log(c/o)<=-.004
 vac=shock and v<=.75*m
 absb=math.log(l/o)<=-.005 and c>=l+.75*(o-l) and v>=m
 return dict(vacuum=vac,absorption=absb,all_shock=shock,high_volume_shock=shock and v>.75*m,always=True)
def px(x,t,q=None):
 for j in range(t+1,min(len(x),t+6)):
  o,_,_,_,v=x[j];z=100/o if q is None else q
  if v>0 and z<=.05*v:return (o,z,j)
 return None
def trade(x,t,w):
 if w is None:return 'missing_signal',np.zeros(5)
 if not w:return 'cash',np.zeros(5)
 a=px(x,t)
 if a is None:return 'miss_entry',np.zeros(5)
 p,q,j=a;b=px(x,t+120,q)
 if b is None:return 'unresolved',None
 r,_,k=b;assert k>j
 return 'closed',np.array([1e4*q*(r*(1-(0 if f==0 else .0002))*(1-f/1e4)-p*(1+(0 if f==0 else .0002))*(1+f/1e4))/100 for f in FEES])
def boot(v):
 if v is None or len(v)<14:return None
 v=np.array(v);n=len(v);rng=np.random.default_rng(261227)
 idx=(rng.integers(0,n,(10000,(n+6)//7,1))+np.arange(7))%n
 a=v[idx.reshape(10000,-1)[:,:n]].mean(axis=1);m=v.mean()
 return dict(mean=float(m),ci=[float(i) for i in np.quantile(a,[.025,.975])],p=float((1+(a-m>=m).sum())/(len(a)+1)))
def holm(p):
 order=np.argsort(p);out=np.zeros(len(p));prior=0
 for j,i in enumerate(order):prior=max(prior,min(1,p[i]*(len(p)-j)));out[i]=prior
 return out.tolist()
def calc(rows):
 states=collections.Counter(s for day in rows for s,v in day)
 known=[v for day in rows for s,v in day if v is not None];closed=[v for day in rows for s,v in day if s=='closed']
 n=sum(len(day) for day in rows)
 day=[sum(v[2] for _,v in day)/4 for day in rows] if len(known)==n else None
 return dict(scheduled=n,states=dict(states),gross_and_net_conditional_closed=np.mean(closed,axis=0).tolist() if closed else None,all_scheduled_bp=np.sum(known,axis=0).tolist() if False else (np.mean(known,axis=0).tolist() if len(known)==n else None),known_sum_bp=np.sum(known,axis=0).tolist(),day=day)
def run():
 x=load();out={'data':{'rows':len(x),'zero_volume':int((x[:,4]==0).sum()),'hash':HASH},'fees':FEES,'phases':{}}
 names=['vacuum','absorption','all_shock','high_volume_shock','always']
 for phase,lo,hi in [('development',dt.date(2025,2,1),dt.date(2025,6,30)),('evaluation',dt.date(2025,7,1),LAST)]:
  arms={k:[] for k in names}
  for day in range((lo-FIRST).days,(hi-FIRST).days+1):
   rr={k:[] for k in names}
   for h in [2,8,14,20]:
    t=day*1440+h*60;sig=signals(x,t)
    for k in names:rr[k].append(trade(x,t,True if k=='always' else None if sig is None else sig[k]))
   for k in names:arms[k].append(rr[k])
  a={k:calc(v) for k,v in arms.items()};ps=[]
  for k in names[:2]:
   v=a[k]['day'];b=a['always']['day'];cash=boot(v);paired=boot(np.asarray(v)-b) if v is not None and b is not None else None
   a[k]['cash_test']=cash;a[k]['paired_always_test']=paired
   ps.append(max(cash['p'],paired['p']) if cash and paired else 1.)
  for k,p in zip(names,holm(ps)):a[k]['holm_joint_p']=p
  for v in a.values():v.pop('day',None)
  out['phases'][phase]=a
 print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':run()
