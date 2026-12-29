import pathlib,sys,hashlib,json,datetime as dt,math,collections
import numpy as np,pyarrow.parquet as pq
P=pathlib.Path;ROOT=P(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'btc-cycle3-liquidity-shock-20261227'))
from study import load,px,boot,FEES,FIRST
SRC=ROOT/'btc-cycle4-funding-2025-20261227'
def marks(p,rec,d):
 assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
 cols=('received_time','event_time','symbol','mark_price','index_price')
 z=pq.read_table(p,columns=list(cols)).to_pydict();base=int(dt.datetime.combine(d,dt.time(),dt.timezone.utc).timestamp()+7*3600)*10**9
 targets=[base+m*60*10**9 for m in [5,10,25,30,45,50]];groups={};prev=-1
 for r,e,s,m,i in zip(*(z[k] for k in cols)):
  assert base<=r<base+3600*10**9 and s=='BTCUSDT' and r>=prev;prev=r
  if any(t-10*10**9<=r<t for t in targets):
   e*=10**6
   try: m,i=map(float,(m,i));valid=math.isfinite(m) and math.isfinite(i) and min(m,i)>0 and e<=r
   except (TypeError,ValueError):valid=False
   groups.setdefault(r,[]).append((e,m,i) if valid else None)
 out=[]
 for t in targets:
  valid=[r for r in groups if t-10*10**9<=r<t]
  if not valid:out.append(None);continue
  g=groups[max(valid)]
  out.append((g[0][1],g[0][2]) if len(g)==1 and g[0] and t-10*10**9<=g[0][0]<t else None)
 return out
def attempt(x,t,w):
 if w is None:return 'missing_signal',np.zeros(5)
 if not w:return 'cash',np.zeros(5)
 a=px(x,t)
 if a is None:return 'miss_entry',np.zeros(5)
 p,q,j=a;b=px(x,t+10,q)
 if b is None:return 'unresolved',None
 r,_,k=b;assert k>j
 return 'closed',np.array([1e4*q*(r*(1-(0 if f==0 else .0002))*(1-f/1e4)-p*(1+(0 if f==0 else .0002))*(1+f/1e4))/100 for f in FEES])
def stats(rr):
 a=[r for day in rr for r in day];counts=collections.Counter(s for s,_ in a);known=[v for s,v in a if v is not None];closed=[v for s,v in a if s=='closed']
 daily=[sum(v[2] for s,v in day)/3 for day in rr] if len(known)==len(a) else None
 return dict(states=dict(counts),scheduled=len(a),net_closed=np.mean(closed,axis=0).tolist() if closed else None,all_scheduled=np.mean(known,axis=0).tolist() if len(known)==len(a) else None,known_sum=np.sum(known,axis=0).tolist(),daily=daily)
def run():
 x=load();recs={r['file']:r for r in (json.loads(l) for l in (SRC/'acquisition-v2.jsonl').read_text().splitlines())}
 names=['cross_mark','cross_index','mark_mom','spot_mom','always']
 allsets={p:{k:[] for k in names} for p in ['development','evaluation']}; quality=collections.Counter();residuals=[]
 for j in range(122):
  d=dt.date(2025,8,1)+dt.timedelta(days=j);phase='development' if d.month<=9 else 'evaluation';name=f'{d}T07.parquet'
  rec=recs[name];z=marks(SRC/'data'/name,rec,d);rr={k:[] for k in names}
  for k,m in enumerate([10,30,50]):
   t=(d-FIRST).days*1440+7*60+m;old,now=z[2*k:2*k+2]
   if old is None or now is None or x[t-1,4]<=0 or x[t-6,4]<=0:wa=[None]*4+[True];quality['missing']+=1
   else:
    M=math.log(now[0]/old[0]);I=math.log(now[1]/old[1]);S=math.log(x[t-1,3]/x[t-6,3])
    wa=[M>=.002 and M-S>=.002,I>=.002 and I-S>=.002,M>=.002,S>=.002,True];quality['eligible']+=1;residuals.append((M-S)*10000)
   for k,w in zip(names,wa):rr[k].append(attempt(x,t,w))
  for k in names:allsets[phase][k].append(rr[k])
 out={}
 for phase,a in allsets.items():
  r={k:stats(v) for k,v in a.items()};v=r['cross_mark']['daily'];b=r['always']['daily'];r['cross_mark']['cash_test']=boot(v) if v is not None else None;r['cross_mark']['paired_always_test']=boot(np.asarray(v)-b) if v is not None and b is not None else None
  for z in r.values():z.pop('daily')
  out[phase]=r
 print(json.dumps(dict(quality=dict(quality),residual_bps_quantiles=np.quantile(residuals,[0,.05,.50,.95,1]).tolist(),phases=out),indent=2,allow_nan=False))
if __name__=='__main__':run()
