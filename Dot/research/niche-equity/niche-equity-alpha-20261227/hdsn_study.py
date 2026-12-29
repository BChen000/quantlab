import study as a,json,datetime as dt,statistics as st,bisect
from pathlib import Path as P
r=json.loads(P('hdsn-acquisition.json').read_text());a.recs[r['name']]=r
def hot(month,kind,data):
 y,m=month;keys=[(y-i,m) for i in range(6)]
 return data[month]>=st.mean(data[k] for k in keys[1:])+2 if all(k in data for k in keys) else None
a.decision=hot
x=a.stock(r['name']);weather=a.weather();rr=[]
for i in range((2017-2010)*12+8):
 month=a.monthadd(2010,1,i)
 if month[1] not in (5,6,7,8):continue
 o=a.opportunity(x,month,'HDSN',weather)
 if o:rr.append(o)
out={}
for phase,rows in [('development',[r for r in rr if r['entry_year']<=2013]),('evaluation',[r for r in rr if r['entry_year']>=2014])]:
 out[phase]=a.summary(rows)
 dates=[r[0].isoformat() for r in x];i=bisect.bisect_left(dates,rows[0]['entry']);j=bisect.bisect_left(dates,rows[-1]['exit']);out[phase]['buy_hold_price_proxy_25bp']=a.netret(x[i][1],x[j][1],25)
base=json.loads(P('results.json').read_text());p={k:v['evaluation']['joint_p'] for k,v in base['strategy'].items()};p['HDSN']=out['evaluation']['joint_p'];prior=0
corr={}
for i,(q,k) in enumerate(sorted((q,k) for k,q in p.items())):
 prior=max(prior,min(1,q*(len(p)-i)));corr[k]=prior
print(json.dumps(dict(HDSN=out,three_family_holm_diagnostic=corr),indent=2,allow_nan=False))
