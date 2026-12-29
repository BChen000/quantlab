import study as a,json,datetime as dt,csv,bisect
from pathlib import Path as P
r=json.loads(P('mcri-acquisition.json').read_text())[0];a.recs[r['name']]=r
x=a.stock(r['name']);ag={(int(r['year']),int(r['month'])):int(r['agp']) for r in csv.DictReader(open('black_hawk_agp.csv'))}
dates=[r[0] for r in x];rr=[]
for i in range(43):
 y,m=a.monthadd(2014,1,i)
 yy,mm=a.monthadd(y,m,3);j=bisect.bisect_left(dates,dt.date(yy,mm,1))
 if j<20 or j+10>=len(x) or dates[j+10]>dt.date(2017,10,31):continue
 s,e=x[j],x[j+10]
 eligible=min(s[5],e[5])>0 and a.st.median(r[4]*r[5] for r in x[j-20:j])>=100000
 signal=ag[y,m]/ag[y-1,m]>=1.05
 rr.append(dict(entry_year=s[0].year,entry=str(s[0]),exit=str(e[0]),signal=signal,eligible=eligible,return_proxy=[a.netret(s[1],e[1],f) for f in a.COSTS] if eligible else None,momentum=x[j-1][4]>x[j-20][4]))
out={}
for phase,rows in [('development',[r for r in rr if r['entry_year']<=2015]),('evaluation',[r for r in rr if r['entry_year']>=2016])]:
 out[phase]=a.summary(rows);j=bisect.bisect_left(dates,dt.date.fromisoformat(rows[0]['entry']));k=bisect.bisect_left(dates,dt.date.fromisoformat(rows[-1]['exit']));out[phase]['buy_hold_price_proxy_25bp']=a.netret(x[j][1],x[k][1],25)
base=json.loads(P('results.json').read_text());p={k:v['evaluation']['joint_p'] for k,v in base['strategy'].items()};p['HDSN']=json.loads(P('hdsn-results.json').read_text())['HDSN']['evaluation']['joint_p'];p['MCRI']=out['evaluation']['joint_p'];prior=0
corr={}
for i,(q,k) in enumerate(sorted((q,k) for k,q in p.items())):
 prior=max(prior,min(1,q*(len(p)-i)));corr[k]=prior
print(json.dumps(dict(MCRI=out,four_family_holm_diagnostic=corr),indent=2,allow_nan=False))
