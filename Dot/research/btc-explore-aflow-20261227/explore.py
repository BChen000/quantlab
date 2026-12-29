import pathlib,json,hashlib,datetime as dt,math
import numpy as np
import pandas as pd
ROOT=pathlib.Path(__file__).resolve().parent
TR=ROOT.parent/"btc-explore-tardis-kraken-20261227"
FEE=(10,38,80)
US=1000000
T=300*US
DAYS=[f"2024-{m:02}-01" for m in range(1,13)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ledger(p):
 return {x["day"]:x for x in map(json.loads,p.read_text().splitlines()) if x.get("status")==200}
def load(p,expected,day,quote):
 if not p.is_file() or sha(p)!=expected:raise ValueError("pin")
 z=pd.read_csv(p)
 if set(z.exchange.unique())!={"kraken"} or not set(z.symbol.unique())<={"XBT/USD","XBT-USD"}:raise ValueError("native")
 e=z.timestamp.to_numpy(dtype=np.int64); l=z.local_timestamp.to_numpy(dtype=np.int64)
 start=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())*US
 if np.any(np.diff(l)<0) or np.any((l<start)|(l>=start+86400*US)):raise ValueError("receipt")
 if quote:
  bid=z.bid_price.to_numpy(float);ask=z.ask_price.to_numpy(float);b=z.bid_amount.to_numpy(float);a=z.ask_amount.to_numpy(float)
  valid=np.isfinite(bid+ask+b+a)&(bid>0)&(ask>bid)&(a>0)&(b>0)
  return e,l,bid,ask,b,a,valid
 price=z.price.to_numpy(float);qty=z.amount.to_numpy(float);side=z.side.map({"buy":1,"sell":-1}).to_numpy(float)
 if not np.all(np.isfinite(price+qty+side)&(price>0)&(qty>0)):raise ValueError("invalid trade")
 if "id" in z and z.id.dropna().duplicated().any():raise ValueError("duplicate trade ids")
 return e,l,price,qty,side,z.duplicated(keep=False).to_numpy()
def at(q,t,age,quote):
 e,l=q[:2];j=np.searchsorted(l,t,side="left")-1
 if j<0 or not (0<t-l[j]<=age and 0<t-e[j]<=age):return None
 if quote and (not q[6][j] or (j>0 and l[j]==l[j-1])):return None
 if not quote and j>0 and l[j]==l[j-1]:return None
 return j
def mid(q,j,quote):return (q[2][j]+q[3][j])/2 if quote else q[2][j]
def execute_print(tr,t):
 e,l=tr[:2];j=np.searchsorted(l,t,side="right")
 while j<len(l) and l[j]<=t+30*US:
  if e[j]>t and e[j]<=t+30*US and (j==0 or l[j]!=l[j-1]) and (j+1==len(l) or l[j]!=l[j+1]):return j
  j+=1
 return None
def feature(q,tr,t,quote):
 age=US if quote else 30*US
 js=[at(q,t-k*60*US,age,quote) for k in range(6)]
 if any(j is None for j in js):return None
 mids=np.array([mid(q,j,quote) for j in js])
 r=1e4*np.log(mids[0]/mids[1]);rv=float(np.sqrt(np.sum((1e4*np.diff(np.log(mids)))**2)))
 e,l,_,qty,side,ambiguous=tr;lo=np.searchsorted(l,t-60*US,side="left");hi=np.searchsorted(l,t,side="left")
 choose=(e[lo:hi]>=t-60*US)&(e[lo:hi]<t)
 if np.any(ambiguous[lo:hi][choose]):return None
 v=qty[lo:hi][choose];s=side[lo:hi][choose]
 if not len(v) or v.sum()<=0:return None
 d=float(v@s/v.sum());lv=np.log1p(v.sum());phase=(t%(86400*US))/(86400*US)*2*np.pi
 x=[r,d,lv]
 if quote:
  j=js[0];_,ql,bid,ask,b,a,valid=q
  spread=1e4*(ask[j]-bid[j])/mids[0];imb=(b[j]-a[j])/(b[j]+a[j])
  p=js[1];stop=j+1
  # Native normalized top-of-book updates, no inference when receipt ties/invalid state.
  if stop<=p+1 or not np.all(valid[p:stop]) or np.any(np.diff(ql[p:stop])==0):return None
  if np.any(q[0][p:stop]>=t):return None
  b0,b1=bid[p:stop-1],bid[p+1:stop];a0,a1=ask[p:stop-1],ask[p+1:stop]
  bv0,bv1=b[p:stop-1],b[p+1:stop];av0,av1=a[p:stop-1],a[p+1:stop]
  ofi=np.sum((b1>=b0)*bv1-(b1<=b0)*bv0-(a1<=a0)*av1+(a1>=a0)*av0)/(b[p]+a[p])
  x += [imb,ofi,spread,rv,math.sin(phase),math.cos(phase)]
 else:x += [rv,math.sin(phase),math.cos(phase)]
 yj=at(q,t+T,age,quote);y=None if yj is None else 1e4*np.log(mid(q,yj,quote)/mids[0])
 return np.array(x),y
def dataset(quote):
 tl=ledger(TR/"acquisition.jsonl");ql=ledger(ROOT/"quote-acquisition.jsonl") if quote else {}
 rows=[];coverage=[]
 for day in DAYS:
  tr=load(TR/"data"/(day+".csv.gz"),tl[day]["sha256"],day,False)
  q=load(ROOT/"quotes"/(day+".csv.gz"),ql[day]["sha256"],day,True) if quote else tr
  start=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())*US
  count=0
  for t in range(start+T,start+86400*US-T,T):
   f=feature(q,tr,t,quote);count+=f is not None
   rows.append((day,t,f,execution(q,tr,t,quote)))
  coverage.append(dict(day=day,features=count,quote_rows=len(q[0]) if quote else None,trade_rows=len(tr[0])))
 return rows,coverage
def execution(q,tr,t,quote):
 ent=t+250000; ex=t+T+250000
 if quote:
  j=at(q,ent,US,True)
  if j is None:return None,"entry_missing",None,None
  ask=q[3][j];qty=1000/ask
  if qty>.1*q[5][j]:return None,"entry_size",None,None
  k=at(q,ex,US,True)
  if k is None or qty>.1*q[4][k]:return None,"exit_unresolved",ent,ex
  gross=mid(q,k,True)/mid(q,j,True)-1
  return (ask,q[2][k],gross),"complete",ent,ex
 j=execute_print(tr,ent)
 if j is None:return None,"entry_missing",None,None
 k=execute_print(tr,ex)
 if k is None:return None,"exit_unresolved",tr[1][j],ex
 return (tr[2][j],tr[2][k],tr[2][k]/tr[2][j]-1),"complete",tr[1][j],tr[1][k]
def ridge(x,y):
 mean=x.mean(0);std=x.std(0);std=np.where(std>1e-12,std,1)
 z=(x-mean)/std;yb=y.mean();beta=np.linalg.solve(z.T@z+np.eye(z.shape[1]),z.T@(y-yb))
 return lambda a:(a-mean)/std@beta+yb
def run(rows,quote):
 train=[r for r in rows if r[0] in DAYS[:6] and r[2] is not None and r[2][1] is not None]
 x=np.array([r[2][0] for r in train]);y=np.array([r[2][1] for r in train])
 if len(x)<30:return {"status":"calibration_insufficient","train":len(x)}
 cont=[1,2,3,5,6,7,8] if quote else [1,2,3,4,5]
 c=ridge(x[:,cont],x[:,0]);r=x[:,0]-c(x[:,cont])
 qd=np.quantile(x[:,1],.2);qv=np.quantile(x[:,2],.8);qr=np.quantile(r,.9)
 flag=lambda z: ((z[:,1]<=qd)&(z[:,2]>=qv)&(z[:,0]-c(z[:,cont])>=qr)).astype(float)
 a=flag(x);B=ridge(x,y);BA=ridge(np.column_stack((x,a)),y)
 ev=[r for r in rows if r[0] in DAYS[6:]]
 predictions=[];err_b=[];err_a=[];fl=0
 for day,t,f,ex in ev:
  if f is None:predictions.append(None);continue
  z,label=f;z=z.reshape(1,-1);a=flag(z);fl+=int(a[0])
  b=float(B(z)[0]);ba=float(BA(np.column_stack((z,a)))[0])
  if label is not None:err_b.append((b-label)**2);err_a.append((ba-label)**2)
  predictions.append((b,ba,float(z[0,5]) if quote else 0.))
 report={"train_rows":len(train),"train_flags":int(flag(x).sum()),"eval_planned":len(ev),"eval_features":sum(v is not None for v in predictions),"eval_labels":len(err_b),"eval_flags":fl,
         "mse_B":float(np.mean(err_b)) if err_b else None,"mse_BA":float(np.mean(err_a)) if err_a else None,"arms":{}}
 for fee in FEE:
  f=fee/1e4
  for name,col in (("B",0),("BA",1),("unconditional",2)):
   gross=[];net=[];known=signals=blocked=miss=unresolved=completed=0;busy=-1
   for row,pred in zip(ev,predictions):
    day,t,features,ex=row
    if pred is None and name!="unconditional":known+=1;gross.append(0.);net.append(0.);continue
    spread=pred[2] if pred else 0
    cc=(spread/2+2)/1e4
    hurdle=1e4*np.log((1+cc)*(1+f)/((1-cc)*(1-f)))
    signal=name=="unconditional" or pred[col]>hurdle
    if not signal:known+=1;gross.append(0.);net.append(0.);continue
    signals+=1
    if t<busy:blocked+=1;known+=1;gross.append(0.);net.append(0.);continue
    result,status,entry,exit=ex
    if status.startswith("entry_"):miss+=1;known+=1;gross.append(0.);net.append(0.);continue
    if status=="exit_unresolved":unresolved+=1;busy=(t//(86400*US)+1)*86400*US;continue
    ask,bid,g=result;busy=exit;completed+=1;known+=1
    gross.append(g*1e4);net.append(1e4*(bid*(1-.0002)*(1-f)/(ask*(1+.0002)*(1+f))-1))
   report["arms"][f"{name}_{fee}"]=dict(signals=signals,busy_skips=blocked,entry_misses=miss,unresolved=unresolved,completed=completed,known=known,planned=len(ev),
       net_bps_grid=float(np.sum(net)/len(ev)) if not unresolved else None,gross_bps_grid=float(np.sum(gross)/len(ev)) if not unresolved else None,
       known_net_sum=float(np.sum(net)),known_gross_sum=float(np.sum(gross)))
 return report
if __name__=="__main__":
 q=ledger(ROOT/"quote-acquisition.jsonl") if (ROOT/"quote-acquisition.jsonl").exists() else {}
 quote=set(q)==set(DAYS)
 rows,coverage=dataset(quote)
 print(json.dumps(dict(mode="quote_approximation" if quote else "trade_only_adaptation",coverage=coverage,results=run(rows,quote)),indent=2,allow_nan=False))

