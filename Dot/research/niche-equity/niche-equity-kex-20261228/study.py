from pathlib import Path
import json,statistics,math,collections,hashlib
from datetime import date
from fractions import Fraction
q=lambda ds: (int(ds[:4]), (int(ds[5:7])-1)//3+1)
labels=json.loads(Path('frozen_labels.json').read_text());acq=json.loads(Path('acquisition.json').read_text());sources=json.loads(Path('sources.json').read_text())
assert hashlib.sha256(Path('frozen_labels.json').read_bytes()).hexdigest()=='531f5363e6b9e952230b1e4ba3287f03d65ebbb5601cddb427fc8f9ed68eb9a9'
assert len(labels)==138 and len(acq)==142 and len(sources)==142
qu=collections.defaultdict(list)
for r in labels:
 assert date(2020,1,1)<=date.fromisoformat(r['date'])<=date(2022,9,30);qu[q(r['date'])].append(r)
base='https://investors.kirbycorp.com/news-releases/news-release-details/kirby-corporation-announces-'
targets={
(2021,1): (2854,4490,'2021-04-29',base+'2021-first-quarter-results',base+'2020-second-quarter-results (H1 7305 less Q2 2815)'),
(2021,2): (2922,2815,'2021-07-29',base+'2021-second-quarter-results',base+'2020-second-quarter-results'),
(2021,3): (1499,1335,'2021-10-28',base+'2021-third-quarter-results',base+'2020-third-quarter-results'),
(2021,4): (2330,1768,'2022-01-27',base+'2021-fourth-quarter-and-full-year/',base+'2020-fourth-quarter-and-full-year'),
(2022,1): (3137,2854,'2022-04-28',base+'2022-first-quarter-results',base+'2021-first-quarter-results'),
(2022,2): (2762,2922,'2022-07-28',base+'2022-second-quarter-results',base+'2021-second-quarter-results'),
(2022,3): (1253,1499,'2022-10-24',base+'2022-third-quarter-results',base+'2021-third-quarter-results')}
out=[];exc=[]
for (yr,k),(y,b,ann,url,prev) in targets.items():
 now=qu[(yr,k)]; old=qu[(yr-1,k)]; n,m=len(now),len(old);a=sum(r['disruption'] for r in now);z=sum(r['disruption'] for r in old)
 if min(n,m)<10:exc.append(dict(quarter=f'{yr}Q{k}',current_n=n,prior_n=m,reason='coverage'));continue
 pred=Fraction(b,1)*(1+Fraction(a,n)-Fraction(z,m));last=max(r['date'] for r in now);days=(date.fromisoformat(ann)-date.fromisoformat(last)).days; assert days>1
 out.append(dict(quarter=f'{yr}Q{k}',n=n,n_prev=m,yes=a,yes_prev=z,predicted=float(pred),actual=y,baseline=b,model_error=float(abs(pred-y)),baseline_error=abs(b-y),dir_correct=((pred-b)*(y-b)>0),source=url,baseline_original_source=prev,announcement=ann,feature_latest_issue=last,report_lead_days=days))
metrics={}
for tag,rows in [('dev',[r for r in out if r['quarter'][:4]=='2021']),('eval',[r for r in out if r['quarter'][:4]=='2022']),('all',out)]:
 n=len(rows);w=sum(r['model_error']<r['baseline_error'] for r in rows);metrics[tag]=dict(n=n,model_mae=statistics.mean(r['model_error'] for r in rows),seasonal_mae=statistics.mean(r['baseline_error'] for r in rows),direction=sum(r['dir_correct'] for r in rows),model_wins=w,iid_sign_p_diagnostic=sum(math.comb(n,k) for k in range(w,n+1))/2**n)
obj=dict(quarter_coverage={f'{y}Q{k}':{'n':len(a),'yes':sum(r['disruption'] for r in a)} for (y,k),a in sorted(qu.items())},excluded=exc,rows=out,metrics=metrics)
Path('results.json').write_text(json.dumps(obj,indent=2));print(json.dumps(obj,indent=2))
