import pathlib,hashlib,json,datetime,bisect,math,collections,statistics as st
import pyarrow.parquet as pq
P=pathlib.Path;SRC=P(__file__).resolve().parent.parent/"btc-cycle2-cryptohftdata-kraken-20261109-15"
U=10**9; AGE=30*U; LAT=250_000_000; F=(0,10,38,80)
def load(day,recs):
 start=int(datetime.datetime.fromisoformat(day).replace(tzinfo=datetime.timezone.utc).timestamp())*U
 rows=[];seen={};meta=collections.Counter()
 cols=("received_time","event_time","symbol","trade_id","price","quantity","trade_time","is_buyer_maker")
 for h in range(24):
  name=f"{day}T{h:02}.parquet";p=SRC/'data'/name
  assert hashlib.sha256(p.read_bytes()).hexdigest()==recs[name]["sha256"]
  x=pq.read_table(p,columns=list(cols)).to_pydict()
  for r,e,s,i,p,q,t,b in zip(*(x[k] for k in cols)):
   assert s=="BTC/USD" and start+h*3600*U<=r<start+(h+1)*3600*U and t==e and isinstance(b,bool)
   e*=10**6; price=float(p);qty=float(q)
   assert math.isfinite(price) and math.isfinite(qty) and min(price,qty)>0
   key=(e,price,qty,b)
   if i in seen:
    if seen[i]!=key: raise ValueError("conflicting duplicate")
    meta['dup']+=1;continue
   seen[i]=key
   if e>r:meta['clock']+=1;continue
   rows.append((r,i,e,price,qty,-1 if b else 1))
 rows.sort(key=lambda x:(x[0],x[1])); times=[r[0] for r in rows];prefix=[0]
 for j,r in enumerate(rows):prefix.append(prefix[-1]+(j>0 and r[1]!=rows[j-1][1]+1))
 meta['accepted']=len(rows)
 return start,rows,times,prefix,dict(meta)
def unique(times,i):return (i==0 or times[i-1]!=times[i]) and (i+1==len(times) or times[i+1]!=times[i])
def prior(rows,times,t):
 i=bisect.bisect_left(times,t)-1
 while i>=0 and times[i]>=t-AGE:
  if t-AGE<=rows[i][2]<t and unique(times,i):return i
  i-=1
def nxt(rows,times,t):
 t+=LAT;i=bisect.bisect_right(times,t)
 while i<len(rows) and times[i]<=t+AGE:
  if t<rows[i][2]<=t+AGE and unique(times,i):return i
  i+=1
def clean(prefix,a,b):return a is not None and b is not None and a<=b and prefix[b+1]==prefix[a+1]
def signals(rows,times,prefix,t):
 l=t-900*U;a=bisect.bisect_left(times,l);b=bisect.bisect_left(times,t);old=prior(rows,times,l);now=prior(rows,times,t)
 if a==b or not clean(prefix,old,now) or not clean(prefix,a,b-1):return None
 z=[r for r in rows[a:b] if l<=r[2]<t]
 bins={(r[0]-l)//(300*U) for r in z if (r[0]-l)//(300*U)==(r[2]-l)//(300*U)}
 if len(bins)!=3 or len(z)<100:return None
 vol=sum(r[4] for r in z)
 if vol<.1:return None
 imb=sum(r[4]*r[5] for r in z)/vol;ret=math.log(rows[now][3]/rows[old][3])
 return {'absorption':imb<=-.4 and ret>=0,'momentum':imb>=.4 and ret>0,'sellflow':imb<=-.4,'buyflow':imb>=.4}
def attempt(rows,times,prefix,t,w):
 if w is None:return "missing_signal",(0.,)*len(F)
 if not w:return "cash",(0.,)*len(F)
 a=nxt(rows,times,t);b=nxt(rows,times,t+7200*U)
 if a is None:return "miss_entry",(0.,)*len(F)
 if not clean(prefix,a,b):return "unresolved",None
 p=rows[a][3];q=rows[b][3]
 return "closed",tuple(10000*(q*(1-(0 if f==0 else .0002))*(1-f/10000)/(p*(1+(0 if f==0 else .0002))*(1+f/10000))-1) for f in F)
def summary(rr):
 c=collections.Counter(s for s,_ in rr);known=[v for _,v in rr if v is not None];closed=[v for s,v in rr if s=='closed']
 avg=lambda v:[st.fmean(r[i] for r in v) for i in range(len(F))] if v else None
 return {'states':dict(c),'scheduled':len(rr),'closed_mean':avg(closed),'all_slots_mean':avg(known) if len(known)==len(rr) else None,'known_sum':[sum(r[i] for r in known) for i in range(len(F))],'positive_gross':sum(v[0]>0 for v in closed)}
def run():
 recs={r["file"]:r for r in (json.loads(l) for l in (SRC/'acquisition.jsonl').read_text().splitlines()) if r['status']==200}
 names=['absorption','momentum','sellflow','buyflow','always']
 phases={p:{k:[] for k in names} for p in ['development','evaluation']};daily={}
 for d in range(9,16):
  date=f"2026-11-{d:02}";start,rows,times,prefix,meta=load(date,recs);phase='development' if d<=11 else 'evaluation';arms={k:[] for k in names}
  for h in range(2,21,2):
   t=start+h*3600*U;sig=signals(rows,times,prefix,t)
   for k in names:arms[k].append(attempt(rows,times,prefix,t,True if k=='always' else None if sig is None else sig[k]))
  for k in names:phases[phase][k].extend(arms[k])
  daily[date]={'meta':meta,**{k:summary(v) for k,v in arms.items()}}
 print(json.dumps({'fees':F,'daily':daily,'aggregate':{p:{k:summary(v) for k,v in a.items()} for p,a in phases.items()}},indent=2,allow_nan=False))
if __name__=='__main__':run()
