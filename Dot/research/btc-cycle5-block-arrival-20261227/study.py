import csv,hashlib,datetime as dt,collections,math,json,sys,pathlib
import numpy as np
P=pathlib.Path;ROOT=P(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'btc-cycle3-liquidity-shock-20261227'))
from study import load,px,boot,FEES,FIRST,START,LAST
NAMES={'alice':('0xb10c_peer-observer-alice.csv','e7ac6bb1275c32a84e0436c1504a81d760f8f9d33fbd1e26ffc4a44a9b6ccee8'),'bob':('0xb10c_peer-observer-bob.csv','3bcc4e6c8d8b0ab9b507294240fddfd7ca01221f3a2f8f5327ce6281ac0a8155')}
def read():
 out={}
 for node,(name,expected) in NAMES.items():
  assert hashlib.sha256(P(name).read_bytes()).hexdigest()==expected
  a=collections.defaultdict(dict)
  for h,b,t in csv.reader(P(name).open()):
   h=int(h);t=int(t)
   if not (START-86400)*1000<=t<(START+((LAST-FIRST).days+1)*86400)*1000:continue
   assert len(b)==64 and all(c in '0123456789abcdef' for c in b)
   a[h][b]=min(t,a[h].get(b,t))
  out[node]=a
 return out
def month(t):return dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).strftime('%Y-%m')
def events(data):
 a,b=data['alice'],data['bob'];pairs={};stats=collections.Counter()
 for h in a.keys()&b.keys():
  z=[(max(a[h][k],b[h][k]),k,a[h][k],b[h][k]) for k in a[h].keys()&b[h].keys() if abs(a[h][k]-b[h][k])<=30000]
  if z:pairs[h]=min(z)
  else:stats['no_agreeing_pair']+=1
 union=collections.defaultdict(set);common=collections.defaultdict(set)
 for node in [a,b]:
  for h,records in node.items():
   union[month(min(records.values()))].add(h)
 for h,(t,*_) in pairs.items():common[month(t)].add(h)
 coverage={}
 for m,hh in sorted(union.items()):
  n=max(hh)-min(hh)+1
  coverage[m]={'union_height_span':n,'paired_heights':len(common[m]),'fraction':len(common[m])/n}
 allowed={m for m,v in coverage.items() if v['fraction']>=.9 and m!='2025-01'}
 if sum('2025-02'<=m<='2025-06' for m in allowed)<2 or sum('2025-07'<=m<='2025-12' for m in allowed)<2:raise ValueError("insufficient coverage")
 ee=[]
 for h in sorted(pairs):
  if h-1 not in pairs or h-2 not in pairs:stats['missing_prev_height']+=1;continue
  t,k,x,y=pairs[h];t1,k1,x1,y1=pairs[h-1];t2,k2,x2,y2=pairs[h-2]
  if not(t2<t1<t and x2<x1<x and y2<y1<y):stats['nonmonotonic']+=1;continue
  if not(x-x1>=1800000 and y-y1>=1800000 and x1-x2<=1800000 and y1-y2<=1800000):continue
  decision=(t+59999)//60000+1 # ceil minute +60s
  conflict=any(any(kk!=kid and tt<decision*60000 for kk,tt in node[hh].items()) for hh,kid in [(h,k),(h-1,k1),(h-2,k2)] for node in [a,b])
  if conflict:stats['known_conflict']+=1;continue
  idx=decision-START//60
  if month(decision*60000) not in allowed:stats['out_of_coverage_month']+=1;continue
  ee.append(idx)
 return sorted(set(ee)),coverage,allowed,dict(stats)
def shock(x,t):
 if t<31 or t>=len(x) or x[t-1,4]<=0 or x[t-31,4]<=0:return None
 return math.log(x[t-1,3]/x[t-31,3])<=-.002
def trades(x,ts,wants,days):
 counts=collections.Counter();values=[];dailies={d:np.zeros(len(FEES)) for d in days};busy_until=-1;frozen=False
 for t,w in zip(ts,wants):
  if t//1440 not in dailies:continue
  counts['scheduled']+=1
  if w is None:counts['missing_signal']+=1;continue
  if not w:counts['cash']+=1;continue
  if frozen or t<=busy_until:counts['busy']+=1;continue
  if t+125>=len(x):counts['unavailable_end']+=1;continue
  a=px(x,t)
  if a is None:counts['miss_entry']+=1;continue
  p,q,j=a;b=px(x,t+120,q)
  if b is None:counts['unresolved']+=1;frozen=True;continue
  r,_,k=b;assert j<k;busy_until=k
  v=np.array([1e4*q*(r*(1-(0 if f==0 else .0002))*(1-f/1e4)-p*(1+(0 if f==0 else .0002))*(1+f/1e4))/100 for f in FEES]);counts['closed']+=1
  dailies[t//1440]+=v;values.append(v)
 result={'states':dict(counts),'calendar_days':len(days),'closed_mean':np.mean(values,axis=0).tolist() if values else None,'known_sum':np.sum(values,axis=0).tolist() if values else [0]*5,'calendar_daily_mean':np.mean(list(dailies.values()),axis=0).tolist() if not frozen and days else None,'cash_test':boot([v[2] for v in dailies.values()]) if not frozen and days else None}
 return result
def run():
 data=read();ts,cov,allowed,meta=events(data);x=load();out={'coverage':cov,'accepted_months':sorted(allowed),'network_metadata':meta,'qualified_event_count':len(ts),'phases':{}}
 for phase,lo,hi in [('development',dt.date(2025,2,1),dt.date(2025,6,30)),('evaluation',dt.date(2025,7,1),LAST)]:
  days=[i for i in range((lo-FIRST).days,(hi-FIRST).days+1) if (FIRST+dt.timedelta(days=i)).strftime('%Y-%m') in allowed]
  ts2=[t for t in ts if t//1440 in days];grid=[d*1440+h*60 for d in days for h in range(24)]
  out['phases'][phase]={'resumption_and_drop':trades(x,ts2,[shock(x,t) for t in ts2],days),'all_resumption':trades(x,ts2,[True]*len(ts2),days),'price_only_hourly':trades(x,grid,[shock(x,t) for t in grid],days)}
 print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':run()
