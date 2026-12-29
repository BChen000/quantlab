import csv, json, math, statistics
from pathlib import Path
from datetime import date
R=list(csv.DictReader(open("calm_inputs.csv")))
for r in R:
    for k in r:
        if k not in {'observation','issuer_release','usda_release'}: r[k]=float(r[k])
    assert r['usda_release']<r['issuer_release']<'2023-01-01'
    r['price_contrib']=(r['egg_current']-r['egg_prior'])*r['sold_m']*(1-r['specialty_frac'])
    r['feed_contrib']=3.5*(r['egg_current']/r['ratio_current']-r['egg_prior']/r['ratio_prior'])*r['produced_m']
    r['gp_contrib']=r['price_contrib']-r['feed_contrib']
out=[]
for i,r in enumerate(R):
    hist=[h for h in R[:i] if h['issuer_release'] < r['usda_release']]
    rec={'observation':r['observation'],'release':r['usda_release'],'issuer':r['issuer_release'],'history':[h['observation'] for h in hist]}
    for kind,key in [('revenue','price_contrib'),('gp','gp_contrib')]:
        b0=r[kind+'_prior_m']; y=r[kind+'_actual_m']
        p={'B0':b0,'E1':b0+r[key]}
        if hist:
            p['B1']=hist[-1][kind+'_actual_m']
            p['B2']=b0+hist[-1][kind+'_actual_m']-hist[-1][kind+'_prior_m']
        if len(hist)>=2:
            recent=hist[-4:]
            p['B3']=b0+statistics.mean(h[kind+'_actual_m']-h[kind+'_prior_m'] for h in recent)
            p['E2']=p['B3']+r[key]-statistics.mean(h[key] for h in recent)
        rec[kind]={'actual':y,'forecast':p}
    out.append(rec)
def signp(w,n): return sum(math.comb(n,k) for k in range(w,n+1))/2**n if n else None
scores=[]
for sample, subset in [('2019-20',out[:8]),('2021-22',out[8:]),('ALL',out)]:
    for target in ['revenue','gp']:
        eligible=[r[target] for r in subset if 'B3' in r[target]['forecast']]
        for k in ['B0','B1','B2','B3','E1','E2']:
            err=[abs(x['forecast'][k]-x['actual']) for x in eligible]
            bench=[abs(x['forecast']['B3']-x['actual']) for x in eligible]
            win=sum(a<b for a,b in zip(err,bench));loss=sum(a>b for a,b in zip(err,bench))
            scores.append(dict(sample=sample,target=target,model=k,n=len(err),mae=statistics.mean(err),rmse=math.sqrt(statistics.mean(x*x for x in err)),wins_vs_B3=win,loss_vs_B3=loss,one_sided_sign_p=signp(win,win+loss)))
# Holm separate 4 economic-model x target comparisons on pooled sample.
primary=[s for s in scores if s['sample']=='ALL' and s['model'] in ('E1','E2')]
last=0
for rank,s in enumerate(sorted(primary,key=lambda x:x['one_sided_sign_p'])):
    last=max(last,min(1,s['one_sided_sign_p']*(len(primary)-rank)));s['holm_p']=last
Path('harder_benchmarks.json').write_text(json.dumps({'rows':out,'scores':scores,'notes':'Common B3-eligible rows only. All prior observations explored; comparisons retrospective.'},indent=2))
for s in scores:
    if s['sample']=='ALL':print(s)
