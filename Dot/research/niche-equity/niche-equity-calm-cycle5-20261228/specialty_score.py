from pathlib import Path
import csv,json,math,statistics
data=list(csv.DictReader(open('calm_inputs.csv')))
mix=list(csv.DictReader(open('specialty_inputs.csv')))
allout=json.loads(Path('wholesale_scores.json').read_text())
rows=allout['rows']; assert len(data)==len(mix)==len(rows)==16
for r,x,out in zip(data,mix,rows):
    assert r['observation']==x['observation']==out['observation']
    assert x['last_reported_date']<r['usda_release']<r['issuer_release']
    out['mix_input']=x
    if not x['eligibility'].startswith('eligible'):continue
    s0=float(r['specialty_frac']);S0=float(x['lag_specialty']);A0=float(x['lag_blended']);C0=(A0-s0*S0)/(1-s0)
    s1=max(0,min(1,s0+float(x['last_current_special_share'])-float(x['last_prior_special_share'])))
    C1=C0+float(r['egg_current'])-float(r['egg_prior'])
    V=float(r['sold_m']); correction=V*(s1-s0)*(S0-C1)
    out['revenue']['forecast']['S1']=out['revenue']['forecast']['E1']+correction
    out['mix_details']={'s0':s0,'s1':s1,'C0':C0,'C1':C1,'S0':S0,'correction':correction}
scores=[]
for sample, rr in [('2019-20',rows[:8]),('2021-22',rows[8:]),('ALL',rows)]:
    eligible=[r['revenue'] for r in rr if 'S1' in r['revenue']['forecast']]
    for k in ['B0','E1','S1','B1','B3']:
        matched=[r for r in eligible if k in r['forecast']]
        err=[abs(r['forecast'][k]-r['actual']) for r in matched];bench=[abs(r['forecast']['E1']-r['actual']) for r in matched]
        win=sum(a<b for a,b in zip(err,bench));loss=sum(a>b for a,b in zip(err,bench));n=win+loss
        scores.append(dict(sample=sample,model=k,n=len(err),mae=statistics.mean(err),rmse=math.sqrt(statistics.mean(e*e for e in err)),wins_vs_E1=win,loss_vs_E1=loss,one_sided_sign_p=sum(math.comb(n,i) for i in range(win,n+1))/2**n if n else None,matched_e1_mae=statistics.mean(bench)))
Path('specialty_scores.json').write_text(json.dumps(dict(rows=rows,scores=scores),indent=2))
for x in scores:
    if x['model'] in ('S1','E1'):print(x)
