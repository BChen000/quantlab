import csv,datetime as dt,math,json,hashlib,pathlib,statistics as st,bisect
import numpy as np
P=pathlib.Path;DATA=P('data');COSTS=(0,10,25,50)
recs={r['name']:r for r in json.loads(P('acquisition.json').read_text())}
def verify(name):
 p=DATA/name;assert hashlib.sha256(p.read_bytes()).hexdigest()==recs[name]['sha256'];return p
def stock(name):
 r=[];prev=None
 for row in csv.DictReader(verify(name).open()):
  d=dt.date.fromisoformat(row['Date']);assert d<=dt.date(2017,11,10) and (prev is None or d>prev);prev=d
  o,h,l,c,v=[float(row[k]) for k in ['Open','High','Low','Close','Volume']]
  assert all(math.isfinite(x) for x in [o,h,l,c,v]) and 0<l<=min(o,c)<=max(o,c)<=h and v>=0
  r.append((d,o,h,l,c,v))
 return r
def monthadd(year,month,delta):
 n=year*12+month-1+delta;return divmod(n,12)[0],divmod(n,12)[1]+1
def egg():
 p=verify('egg-2008-2017.json');j=json.loads(p.read_text());assert j['status']=='REQUEST_SUCCEEDED'
 s=j['Results']['series'];assert len(s)==1 and s[0]['seriesID']=='APU0000708111'
 a={}
 for r in s[0]['data']:
  y=int(r['year']);m=int(r['period'][1:]);assert 2008<=y<=2017 and 1<=m<=12
  a[y,m]=float(r['value'])
 return a
def weather():
 r=csv.DictReader(l for l in verify('weather-2004-2022.csv').open() if not l.startswith('#'));a={}
 for z in r:
  y,m=int(z['Date'][:4]),int(z['Date'][4:]);assert 2004<=y<=2022 and 1<=m<=12
  if y<=2017:a[y,m]=float(z['Value'])
 return a
def decision(month,kind,a):
 y,m=month
 if kind=='CALM':
  keys=[month,monthadd(y,m,-12),monthadd(y,m,-1)]
  if not all(k in a for k in keys):return None
  p,prior,last=[a[k] for k in keys];return p/prior>=1.15 and p>last
 if m not in [10,11,12,1,2,3]:return None
 keys=[(y-i,m) for i in range(6)]
 if not all(k in a for k in keys):return None
 return a[y,m]<=st.mean(a[k] for k in keys[1:])-2.
def netret(a,b,cost):
 f=cost/1e4;return b*(1-f)/(a*(1+f))-1
def opportunity(s,month,kind,data):
 y,m=month;yy,mm=monthadd(y,m,2);d=dt.date(yy,mm,1)
 dates=[r[0] for r in s];i=bisect.bisect_left(dates,d)
 if i<20 or i+10>=len(s) or dates[i+10]>dt.date(2017,10,31):return None
 if kind=='SPH' and m not in (10,11,12,1,2,3):return None
 if dates[i].month!=mm:return None
 en,ex=s[i],s[i+10];eligible=min(en[5],ex[5])>0 and st.median(r[4]*r[5] for r in s[i-20:i])>=100000
 sig=decision(month,kind,data)
 raw=[netret(en[1],ex[1],c) for c in COSTS] if eligible else None
 return dict(entry_year=en[0].year,entry=en[0].isoformat(),exit=ex[0].isoformat(),signal=sig,momentum=s[i-1][4]>s[i-20][4],eligible=eligible,return_proxy=raw)
def bootstrap(v,seed=261227,B=10000):
 a=np.asarray(v);n=len(a)
 if n<6:return None
 rng=np.random.default_rng(seed);idx=(rng.integers(0,n,(B,(n+2)//3,1))+np.arange(3))%n
 b=a[idx.reshape(B,-1)[:,:n]].mean(axis=1);m=a.mean()
 return {'mean_bp':float(m*1e4),'ci_bp':(np.quantile(b,[.025,.975])*1e4).tolist(),'p':float((1+(b-m>=m).sum())/(B+1))}
def summary(rows):
 if not rows:return {}
 known=[r for r in rows if r['eligible'] and r['signal'] is not None];sel=[r for r in known if r['signal']]
 c={};ps=[]
 for i,k in enumerate(COSTS):
  v=[r['return_proxy'][i] if r['signal'] else 0 for r in known]
  b=[r['return_proxy'][i] for r in known]
  c[str(k)]={'net_mean_selected_bp':st.mean(r['return_proxy'][i] for r in sel)*1e4 if sel else None,'net_mean_slot_bp':st.mean(v)*1e4 if v else None,'matched_always_long_slot_bp':st.mean(b)*1e4 if b else None,'matched_momentum_slot_bp':st.mean(r['return_proxy'][i] if r['momentum'] else 0 for r in known)*1e4 if known else None,'total_selected_compound':float(np.prod(1+np.array(v))-1),'total_matched_compound':float(np.prod(1+np.array(b))-1)}
  if k==25:
   c[str(k)]['cash_test']=bootstrap(v);c[str(k)]['paired_always_test']=bootstrap(np.asarray(v)-b) if b else None
   ps=[c[str(k)][h]['p'] for h in ('cash_test','paired_always_test') if c[str(k)][h]]
 return dict(scheduled=len(rows),eligible=len(known),missing=len(rows)-len(known),triggers=len(sel),gross_positive=sum(r['return_proxy'][0]>0 for r in sel),costs=c,joint_p=max(ps) if len(ps)==2 and len(sel)>0 and len(known)==len(rows) else 1.0)
def run():
 out={'data_scope':'2010-2017 pre-2023 fallback; adjusted-price proxy, no independently verified actions or actual fills', 'costs_bp_per_leg':COSTS,'strategy':{}}
 for kind,name,data in [('CALM','calm-2017.csv',egg()),('SPH','sph-2017.csv',weather())]:
  s=stock(name);rows=[]
  for i in range((2017-2010)*12+8):
   month=monthadd(2010,1,i);r=opportunity(s,month,kind,data)
   if r:rows.append(r)
  d={};out['strategy'][kind]=d
  for phase,x in [('development',[r for r in rows if r['entry_year']<=2013]),('evaluation',[r for r in rows if r['entry_year']>=2014])]:
   d[phase]=summary(x)
   if x:
    dates=[r[0].isoformat() for r in s];e=bisect.bisect_left(dates,x[0]['entry']);z=bisect.bisect_left(dates,x[-1]['exit'])
    d[phase]['buy_hold_price_proxy_25bp']=netret(s[e][1],s[z][1],25)
  d['source_metadata']={'rows':len(s),'first':str(s[0][0]),'last':str(s[-1][0]),'alternative_months':len(data)}
 p=sorted([(v['evaluation']['joint_p'],k) for k,v in out['strategy'].items()]);prior=0
 for rank,(q,k) in enumerate(p):prior=max(prior,min(1,q*(2-rank)));out['strategy'][k]['evaluation']['holm_joint_p']=prior
 print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':run()
