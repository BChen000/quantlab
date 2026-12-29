import csv,json,pathlib,re,datetime,math,statistics,hashlib
P=pathlib.Path
r=list(csv.DictReader(open('calm_inputs.csv')))
w=list(csv.DictReader(open('wholesale_inputs.csv')))
a=json.loads(P('wholesale_acquisition.json').read_text())
assert len(r)==len(w)==len(a)==16
hard=json.loads(P('harder_benchmarks.json').read_text())
rows=hard['rows']
for i,(row,source,acq,output) in enumerate(zip(r,w,a,rows)):
    assert row['usda_release']==source['date']==acq['chosen']==output['release']
    assert hashlib.sha256(P(acq['file']).read_bytes()).hexdigest()==acq['sha256']
    text=P(acq['file']).with_suffix('.txt').read_text()
    dt=datetime.date.fromisoformat(source['date'])
    assert dt.strftime('%A, %B ')+str(dt.day)+', '+str(dt.year) in text,(dt,text[:200])
    vals=[float(source[k]) for k in ['current_loads','current_cents','prior_loads','prior_cents']]
    assert all(v>0 for v in vals)
    rowtext=[line for line in P('wholesale_rows.txt').read_text().splitlines() if line.startswith(source['date']+' |')][0].split(' | ')[2]
    assert rowtext.startswith('GL W L')
    for v in vals: assert f'{v:.2f}' in rowtext
    expected=float(row['sold_m'])*(1-float(row['specialty_frac']))*(vals[1]-vals[3])/100
    feed=3.5*float(row['produced_m'])*(float(row['egg_current'])/float(row['ratio_current'])-float(row['egg_prior'])/float(row['ratio_prior']))
    output['revenue']['forecast']['W1']=float(row['revenue_prior_m'])+expected
    output['gp']['forecast']['W1']=float(row['gp_prior_m'])+expected-feed
    output['wholesale_input']=source
scores=[]
for sample, subset in [('2019-20',rows[:8]),('2021-22',rows[8:]),('ALL',rows)]:
    for target in ['revenue','gp']:
        eligible=[row[target] for row in subset if 'B3' in row[target]['forecast']]
        for k in ['B0','B1','B2','B3','E1','E2','W1']:
            err=[abs(x['forecast'][k]-x['actual']) for x in eligible];bench=[abs(x['forecast']['B3']-x['actual']) for x in eligible];prev=[abs(x['forecast']['E1']-x['actual']) for x in eligible]
            win=sum(a<b for a,b in zip(err,bench));loss=sum(a>b for a,b in zip(err,bench));n=win+loss
            scores.append(dict(sample=sample,target=target,model=k,n=len(err),mae=statistics.mean(err),rmse=math.sqrt(statistics.mean(e*e for e in err)),wins_vs_B3=win,loss_vs_B3=loss,wins_vs_E1=sum(a<b for a,b in zip(err,prev)),p=sum(math.comb(n,k) for k in range(win,n+1))/2**n if n else None))
primary=[s for s in scores if s['sample']=='ALL' and s['model'] in ('E1','E2','W1')]
last=0
for rank,s in enumerate(sorted(primary,key=lambda x:x['p'])):
    last=max(last,min(1,s['p']*(len(primary)-rank)));s['holm6']=last
P('wholesale_scores.json').write_text(json.dumps(dict(rows=rows,scores=scores),indent=2))
for s in primary:print(s)
