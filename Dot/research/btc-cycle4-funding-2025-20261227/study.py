import pathlib,hashlib,json,datetime as dt,collections,math,sys
import numpy as np,pyarrow.parquet as pq
P=pathlib.Path;ROOT=P(__file__).resolve().parent.parent
# Reuse our own already-reviewed candle loading, price eligibility and deterministic bootstrap functions only.
sys.path.insert(0,str(ROOT/'btc-cycle3-liquidity-shock-20261227'))
from study import load,px,boot,holm,FEES,FIRST
def signal(p,day,record):
 assert hashlib.sha256(p.read_bytes()).hexdigest()==record['sha256']
 if record.get('raw_file'):
  assert hashlib.sha256((p.parent/record['raw_file']).read_bytes()).hexdigest()==record['raw_sha256']
 cols=['received_time','event_time','symbol','mark_price','index_price','funding_rate','next_funding_time']
 x=pq.read_table(p,columns=cols).to_pydict()
 base=int(dt.datetime.combine(day,dt.time(),dt.timezone.utc).timestamp())
 t=(base+7*3600+55*60)*10**9
 cutoff=(base+8*3600)*1000
 last=-1;meta=collections.Counter();candidates={}
 for r,e,s,m,i,f,n in zip(*(x[k] for k in cols)):
  if s!='BTCUSDT' or not (base+7*3600)*10**9<=r<(base+8*3600)*10**9:raise ValueError('symbol/hour')
  meta['rows']+=1
  if r<last:meta['receipt_inversion']+=1
  last=r
  if not t-10*10**9<=r<t:continue
  if not t-10*10**9<=e*10**6<=r:meta['clock_invalid']+=1;continue
  try: m,i,f=map(float,[m,i,f]);assert np.isfinite([m,i,f]).all() and min(m,i)>0 and n==cutoff
  except (TypeError,ValueError,AssertionError):meta['invalid_snapshot']+=1;continue
  candidates.setdefault(r,[]).append((m,i,f))
 for r in sorted(candidates,reverse=True):
  if len(candidates[r])!=1:meta['ambiguous']+=1;continue
  m,i,f=candidates[r][0];return (f,m/i-1),dict(meta)
 return None,dict(meta)
def attempt(x,t,w):
 if w is None:return 'missing_signal',np.zeros(5)
 if not w:return 'cash',np.zeros(5)
 a=px(x,t)
 if a is None:return 'miss_entry',np.zeros(5)
 p,q,j=a;b=px(x,t+(12*60-(7*60+55)),q)
 if b is None:return 'unresolved',None
 r,_,k=b; assert k>j
 return 'closed',np.array([1e4*q*(r*(1-(0 if f==0 else .0002))*(1-f/1e4)-p*(1+(0 if f==0 else .0002))*(1+f/1e4))/100 for f in FEES])
def summary(rr):
 counts=collections.Counter(s for s,v in rr);known=[v for s,v in rr if v is not None];closed=[v for s,v in rr if s=='closed']
 return {'scheduled':len(rr),'states':dict(counts),'closed_mean':np.mean(closed,axis=0).tolist() if closed else None,'known_sum':np.sum(known,axis=0).tolist() if known else None,'all_calendar_mean':np.mean(known,axis=0).tolist() if len(known)==len(rr) and known else None,'complete_case_mean':np.mean([v for s,v in rr if s not in ['missing_signal','unresolved']],axis=0).tolist() if any(s not in ['missing_signal','unresolved'] for s,_ in rr) else None}
def run():
 x=load();recs={r['file']:r for r in (json.loads(l) for l in P('acquisition-v2.jsonl').read_text().splitlines())}
 names=['negative_funding','positive_funding','negative_premium','always'];daily={};allsets={p:{k:[] for k in names} for p in ['development','evaluation']}
 for j in range(122):
  d=dt.date(2025,8,1)+dt.timedelta(days=j);name=f'{d}T07.parquet'; p='development' if d.month<=9 else 'evaluation'
  rec=recs.get(name);s,meta=signal(P('data')/name,d,rec) if rec and rec['status']==200 else (None,{'missing_file':1})
  t=(d-FIRST).days*1440+7*60+55
  wishes=[None,None,None,True] if s is None else [s[0]<0,s[0]>=.0001,s[1]<=-.0005,True]
  arms={k:attempt(x,t,w) for k,w in zip(names,wishes)}
  for k,a in arms.items():allsets[p][k].append(a)
  daily[str(d)]={'metadata':meta,'signal_available':s is not None,'states':{k:v[0] for k,v in arms.items()}}
 result={}
 for phase,a in allsets.items():
  out={k:summary(v) for k,v in a.items()};ps=[]
  for k in names[:3]:
   r=a[k];b=a['always'];valid=all(s not in ['missing_signal','unresolved'] for s,v in r)
   v=[float(v[2]) for s,v in r] if valid else None
   pair=[float(v[2]-w[2]) for (s,v),(z,w) in zip(r,b)] if valid and all(w is not None for _,w in b) else None
   cash=boot(v) if v is not None else None;paired=boot(pair) if pair is not None else None
   out[k].update(cash_test=cash,paired_always_test=paired)
   ps.append(max(cash['p'],paired['p']) if cash and paired else 1.)
  for k,p in zip(names,holm(ps)):out[k]['holm_joint_p']=p
  result[phase]=out
 print(json.dumps({'fees':FEES,'daily':daily,'aggregate':result},indent=2,allow_nan=False))
if __name__=='__main__':run()
