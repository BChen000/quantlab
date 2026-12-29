import csv,json,datetime,statistics,math
from pathlib import Path
root=Path(__file__).resolve().parent
rows=[]
for r in csv.DictReader((root/'calm_inputs.csv').open()):
 d={k:float(v) if k not in ('observation','usda_release','issuer_release') else v for k,v in r.items()}
 assert d['usda_release'] < d['issuer_release'] < '2023-01-01'
 d['forecast_delta']=d['sold_m']*(1-d['specialty_frac'])*(d['egg_current']-d['egg_prior'])
 d['feed_delta']=3.5*d['produced_m']*(d['egg_current']/d['ratio_current']-d['egg_prior']/d['ratio_prior'])
 d['forecast_revenue']=d['revenue_prior_m']+d['forecast_delta'];d['forecast_gp']=d['gp_prior_m']+d['forecast_delta']-d['feed_delta'];d['price_only_gp']=d['gp_prior_m']+d['forecast_delta']
 d['lead_days']=(datetime.date.fromisoformat(d['issuer_release'])-datetime.date.fromisoformat(d['usda_release'])).days
 rows.append(d)
def calc(rs,forecast,base,actual):
 e=[abs(r[forecast]-r[actual]) for r in rs];b=[abs(r[base]-r[actual]) for r in rs];wins=sum(x<y for x,y in zip(e,b));n=len(e)
 return {'n':n,'mae':statistics.mean(e),'baseline_mae':statistics.mean(b),'wins':wins,'nominal_one_sided_sign_p':sum(math.comb(n,i) for i in range(wins,n+1))/2**n}
result={}
for name,rs in [('2019_2020',rows[:8]),('2021',rows[8:12]),('2022',rows[12:]),('all',rows)]:
 result[name]={'revenue':calc(rs,'forecast_revenue','revenue_prior_m','revenue_actual_m'),'gp':calc(rs,'forecast_gp','gp_prior_m','gp_actual_m'),'price_only_gp_mae':statistics.mean(abs(r['price_only_gp']-r['gp_actual_m']) for r in rs)}
(root/'calm_business_results.json').write_text(json.dumps({'summary':result,'rows':rows},indent=2));print(json.dumps(result,indent=2))
