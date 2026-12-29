"""Stage1 isolated BTC/USD minute-candle forecast/price-proxy studies. No network."""
import csv,json,hashlib,math,random,statistics
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
from zoneinfo import ZoneInfo
from array import array
ROOT=Path(__file__).resolve().parent
FILE=ROOT/"bitstamp-updates.csv"
EXPECTED="f17f02f381f7cbbfed3047ce62bb9ce74eb53d39ec6635a38bc30ccde9483de6"
FIRST=date(2025,1,8);LAST=date(2025,12,31);N=(LAST-FIRST).days+1
START=int(datetime(2025,1,8,tzinfo=timezone.utc).timestamp())
FEES=[0,2.5,10,38,80];NS=1440*N
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for x in iter(lambda:f.read(1<<20),b""):h.update(x)
 return h.hexdigest()
class Data:
 def __init__(self):
  self.o=array("d",[math.nan])*NS; self.c=array("d",[math.nan])*NS; self.v=array("d",[math.nan])*NS
  self.rows=0; self.zero=0
 def load(self):
  assert FILE.is_file() and not FILE.is_symlink() and sha(FILE)==EXPECTED
  with FILE.open(newline="") as f:
   rr=csv.DictReader(f)
   assert rr.fieldnames==["timestamp","open","high","low","close","volume"]
   last=-1
   for row in rr:
    ts=int(row["timestamp"])
    if ts<START or ts>=START+NS*60:continue # price fields outside fixed evaluation never decoded
    delta=ts-START
    if delta%60 or ts<=last:raise ValueError("timestamp/duplicate")
    last=ts;i=delta//60
    o,h,l,c,v=(float(row[k]) for k in ("open","high","low","close","volume"))
    if not all(math.isfinite(z) for z in (o,h,l,c,v)) or not(0<l<=min(o,c)<=max(o,c)<=h and v>=0):raise ValueError("candle")
    if not math.isnan(self.o[i]):raise ValueError("duplicate")
    self.o[i]=o;self.c[i]=c;self.v[i]=v;self.rows+=1;self.zero+=v==0
  return {"expected":NS,"rows":self.rows,"zero_volume":self.zero,"gaps":NS-self.rows,"sha256":EXPECTED,"start":str(FIRST),"end":str(LAST)}
 def mark(self,t,max_age=1):
  # t is decision boundary in integral minutes. Close of preceding minute only.
  for j in range(t-1,t-max_age-1,-1):
   if 0<=j<NS and self.v[j]>0:return self.c[j]
  return None
 def execpx(self,t,qty=None):
  for j in range(t+1,t+6):
   if 0<=j<NS and self.v[j]>0 and self.o[j]>0:
    q=100/self.o[j] if qty is None else qty
    if q<=.05*self.v[j]:return (self.o[j],q,j)
  return None
def zero(state="cash"):return {"state":state,"gross_bp":0.,"net":{str(f):0. for f in FEES}}
def trade(d,entry,exit,want):
 if want is None:return zero("missing_signal")
 if not want:return zero()
 a=d.execpx(entry)
 if a is None:return zero("miss_entry")
 pa,q,ta=a;b=d.execpx(exit,q)
 if b is None:return {"state":"unresolved","entry_price_proxy":None} # not expose individual price
 pb,_,tb=b; assert ta<tb
 gross=10000*(pb/pa-1)
 net={}
 for f in FEES:
  concession=0 if f==0 else .0002
  v=q*(pb*(1-concession)*(1-f/10000)-pa*(1+concession)*(1+f/10000))
  net[str(f)]=v/100*10000
 return {"state":"closed","gross_bp":gross,"net":net}
def moments(rows,key,fee):
 valid=[r[key] for r in rows if r[key]["state"]!="unresolved"]
 counts={s:sum(r[key]["state"]==s for r in rows) for s in ["cash","missing_signal","miss_entry","closed","unresolved"]}
 closed=[x for x in valid if x["state"]=="closed"]
 net=[x["net"][str(fee)] for x in valid];nclosed=[x["net"][str(fee)] for x in closed]
 equity=peak=0.;dd=0.
 for x in net:equity+=x;peak=max(peak,equity);dd=min(dd,equity-peak)
 return {"scheduled":len(rows),"counts":counts,"gross_closed_mean_bp":statistics.mean(x["gross_bp"] for x in closed) if closed else None,
 "net_closed_mean_bp":statistics.mean(nclosed) if nclosed else None,"net_known_sum_bp":sum(net),"net_per_scheduled_bp":sum(net)/len(rows) if len(valid)==len(rows) else None,
 "terminal_sample_path_drawdown_bp":dd if len(valid)==len(rows) else None,"positive_days":sum(x>0 for x in net)}
def boot(values,seed=26122027,B=10000,block=7):
 n=len(values)
 if n<2*block or max(values)==min(values):return None
 m=statistics.mean(values);rng=random.Random(seed);bs=[]
 for j in range(B):
  total=0.;count=0
  while count<n:
   s=rng.randrange(n);take=min(block,n-count)
   total+=sum(values[(s+k)%n] for k in range(take));count+=take
  bs.append(total/n)
 bs.sort()
 return {"n":n,"mean":m,"lower":bs[int(.025*B)],"upper":bs[int(.975*B)],"one_sided_centered_p":(1+sum(x-m>=m for x in bs))/(B+1)}
def holm(ps):
 order=sorted(range(len(ps)),key=lambda i:ps[i]);result=[0.]*len(ps);prev=0
 for j,i in enumerate(order):
  prev=max(prev,min(1,ps[i]*(len(ps)-j)));result[i]=prev
 return result
def analyse(rows,names,ctrl):
 gross={n:{str(f):moments(rows,n,f) for f in FEES} for n in names+list(ctrl.values())}
 infer={}
 for n in names:
  b=ctrl[n];v=[r[n]["net"]["10"] for r in rows if r[n]["state"]!="unresolved"]
  pair=[r[n]["net"]["10"]-r[b]["net"]["10"] for r in rows if r[n]["state"]!="unresolved" and r[b]["state"]!="unresolved"]
  infer[n]={"cash":boot(v) if len(v)==len(rows) else None,"activity":boot(pair) if len(pair)==len(rows) else None}
 pv=[max(infer[n]["cash"]["one_sided_centered_p"],infer[n]["activity"]["one_sided_centered_p"]) if infer[n]["cash"] and infer[n]["activity"] else 1 for n in names]
 for n,p in zip(names,holm(pv)):infer[n]["intersection_union_holm_p"]=p
 return {"metrics":gross,"inference_10bp":infer}
def clock(day,h,m,dst):
 # fixed EST literal vs America/New_York in separate sensitivity
 d=FIRST+timedelta(days=day)
 tz=ZoneInfo("America/New_York") if dst else timezone(timedelta(hours=-5))
 return (int(datetime(d.year,d.month,d.day,h,m,tzinfo=tz).timestamp())-START)//60
def shen(d,dst):
 signals=[]; original=[]
 for i in range(N):
  prev=d.mark(clock(i-1,17,0,dst));mor=d.mark(clock(i,9,30,dst));pre=d.mark(clock(i,16,0,dst));dec=d.mark(clock(i,16,30,dst));end=d.mark(clock(i,17,0,dst))
  on=None if prev is None or mor is None else mor/prev-1
  sl=None if pre is None or dec is None else dec/pre-1
  lh=None if dec is None or end is None else end/dec-1
  fl={"on":None if on is None else on>0,"sl":None if sl is None else sl<0,"both":None if on is None or sl is None else on>0 and sl<0}
  signals.append(fl)
  if None not in (on,sl,lh):
   original.append((i,10000*lh*(1 if on>0 else -1),10000*lh*(1 if sl<0 else -1),10000*lh*(1 if on>0 and sl<0 else -1 if on<=0 and sl>=0 else 0)))
 split=(date(2025,7,1)-FIRST).days;freq={}
 for n in ["on","sl","both"]:
  valid=[s[n] for s in signals[:split] if s[n] is not None];freq[n]=sum(valid)/len(valid)
 rr=random.Random(26122027);rows=[]
 for i,s in enumerate(signals):
  entry=clock(i,16,30,dst);exit=clock(i,17,0,dst)
  r={n:trade(d,entry,exit,s[n]) for n in s}
  r["always_long"]=trade(d,entry,exit,True)
  for n in s:
   u=rr.random();r["random_"+n]=trade(d,entry,exit,None if s[n] is None else u<freq[n])
  rows.append(r)
 names=["on","sl","both"];ctrl={n:"random_"+n for n in names}
 out=analyse(rows[split:],names,ctrl);out["always_long"]={str(f):moments(rows[split:],"always_long",f) for f in FEES}
 out["train_signal_freq"]=freq;out["train_days"]=split;out["eval_days"]=len(rows)-split
 orig=[x for x in original if x[0]>=split]
 out["original_signed_gross_reference_only"]={"paired_days":len(orig),"on_mean_bp":statistics.mean(x[1] for x in orig),"sl_mean_bp":statistics.mean(x[2] for x in orig),"both_mean_bp":statistics.mean(x[3] for x in orig)}
 out["train_gross_proxy_diagnostic"]={n:moments(rows[:split],n,10) for n in names}
 return out
def curve(d):
 curves=[]
 for i in range(N):
  ps=[d.mark(i*1440+h*60,5) for h in range(24)]
  curves.append(None if any(x is None for x in ps) else [math.log(x/ps[0]) for x in ps])
 rows=[];rng=random.Random(6432026);pred=[]
 for i in range(182,N):
  training=[x for x in curves[i-182:i] if x is not None];r={}
  if len(training)<165:
   for n in ["fmean","hurdle","random_fmean","random_hurdle"]:r[n]=zero("missing_signal")
  else:
   mu=[statistics.mean(x[h] for x in training) for h in range(24)]
   lo=min(range(1,23),key=lambda h:mu[h]);hi=max(range(lo+1,24),key=lambda h:mu[h])
   edge=(mu[hi]-mu[lo])*10000;pred.append(edge)
   dur=hi-lo;randlo=rng.randrange(1,24-dur);rhi=randlo+dur
   for n,flag in [("fmean",edge>0),("hurdle",edge>=100)]:
    r[n]=trade(d,i*1440+lo*60,i*1440+hi*60,flag)
    r["random_"+n]=trade(d,i*1440+randlo*60,i*1440+rhi*60,flag)
  rows.append(r)
 r=analyse(rows,["fmean","hurdle"],{"fmean":"random_fmean","hurdle":"random_hurdle"});r["predicted_log_edge_bp"]={"valid_days":len(pred),"mean":statistics.mean(pred) if pred else None,"max":max(pred) if pred else None};return r
def selftest():
 class Fake:
  def execpx(self,t,qty=None):return (100 if t==10 else 105,1 if qty is None else qty,t+1)
 x=trade(Fake(),10,20,True)
 assert x["state"]=="closed" and abs(x["gross_bp"]-500)<1e-8
 expected=10000*(1.05*(1-.0002)*(1-.001)-(1+.0002)*(1+.001))
 assert abs(x["net"]["10"]-expected)<1e-8
 assert holm([.01,.04,.03])==[.03,.06,.06]
 assert trade(Fake(),10,20,None)["state"]=="missing_signal"
if __name__=="__main__":
 selftest();d=Data();meta=d.load()
 out={"source":meta,"shen_fixed_EST":shen(d,False),"shen_DST_sensitivity":shen(d,True),"curve_fmean":curve(d),
 "scope":"Stage 1 $100 size diagnostic candle price-proxy only; no actual fills/protected holdout; all 2025 only."}
 print(json.dumps(out,indent=2,allow_nan=False))
