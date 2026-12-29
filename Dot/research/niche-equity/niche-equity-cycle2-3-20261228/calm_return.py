import csv,json,datetime as dt,decimal as dec,statistics as st,math,random,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent; D=P.parent/'niche-equity-data-20261228'; num=dec.Decimal
calendar_holidays='''2018-01-01 2018-01-15 2018-02-19 2018-03-30 2018-05-28 2018-07-04 2018-09-03 2018-11-22 2018-12-05 2018-12-25
2019-01-01 2019-01-21 2019-02-18 2019-04-19 2019-05-27 2019-07-04 2019-09-02 2019-11-28 2019-12-25
2020-01-01 2020-01-20 2020-02-17 2020-04-10 2020-05-25 2020-07-03 2020-09-07 2020-11-26 2020-12-25
2021-01-01 2021-01-18 2021-02-15 2021-04-02 2021-05-31 2021-07-05 2021-09-06 2021-11-25 2021-12-24
2022-01-17 2022-02-21 2022-04-15 2022-05-30 2022-06-20 2022-07-04 2022-09-05 2022-11-24 2022-12-26'''.split()
start=dt.date(2018,1,1);end=dt.date(2023,1,1);sessions=[]
while start<end:
 if start.weekday()<5 and str(start) not in calendar_holidays:sessions.append(str(start))
 start+=dt.timedelta(days=1)
assert [sum(s.startswith(str(y)) for s in sessions) for y in range(2018,2023)]==[251,252,253,252,251]
files=[D/f'{y}-{m:02d}.json' for y in range(2019,2023) for m in range(1,13)]
assert all(f.exists() for f in files),'missing monthly source file'
bar={};hashes={}
for f in files:
 raw=f.read_bytes();hashes[f.name]=hashlib.sha256(raw).hexdigest(); j=json.loads(raw)['data'];assert j['status']=='success'
 for row in j['rows']:
  date,sym,*v=row;assert date<'2023-01-01' and date.startswith(f.stem)
  if sym!='CALM':continue
  assert date in sessions and date not in bar
  try:
   o,h,l,c=map(num,v[:4]);volume=int(v[4]);assert min(o,h,l,c)>0 and l<=min(o,c)<=max(o,c)<=h and volume>0
  except Exception:bar[date]=None;continue
  bar[date]=(o,h,l,c,volume)
# Required action data before opening price calculation.
acts={}
for k in ['dividend','split']:
 f=D/f'CALM_{k}.json';raw=f.read_bytes();hashes[f.name]=hashlib.sha256(raw).hexdigest();j=json.loads(raw);assert j['query_execution_status']=='Success';acts[k]=j['rows'];assert all(r['ex_date']<'2023-01-01' and r['act_symbol']=='CALM' for r in acts[k])
assert not acts['split'],'split must be resolved, not silently ignored'
assert len({r['ex_date'] for r in acts['dividend']})==len(acts['dividend'])
dividends={r['ex_date']:num(r['amount']) for r in acts['dividend']};assert all(v>=0 for v in dividends.values())
# Firmly preserve all opportunities and exclusions before calculating returns.
inputs=json.loads((P/'calm_business_results.json').read_text())['rows'];planned=[];previous_exit=None
for r in inputs:
 e=next(t for t in sessions if t>r['usda_release']);x=next(t for t in sessions if t>r['issuer_release']);assert e<x<'2023-01-01' and (previous_exit is None or e>previous_exit);previous_exit=x
 required=sessions[sessions.index(e)-20:sessions.index(x)+1];missing=[t for t in required if not bar.get(t)]
 rec={'observation':r['observation'],'entry':e,'exit':x,'signal_long':r['forecast_delta']>0,'missing_or_invalid':missing,'prior_adv_ok':False,'eligible':False}
 if not missing:
  adv=st.median(bar[t][3]*bar[t][4] for t in required[:20]);rec['prior_adv_ok']=adv>=100000;rec['eligible']=rec['prior_adv_ok']
 planned.append(rec)
# Separate eligibility evidence, no return calculation in preceding loop.
(P/'calm_return_eligibility.json').write_text(json.dumps(planned,indent=2)); print('eligibility',[(r['observation'],r['eligible'],len(r['missing_or_invalid'])) for r in planned])
def net(e,x,fee):
 a=bar[e][0];b=bar[x][0];div=sum((v for t,v in dividends.items() if e<t<=x),num(0));f=num(fee)/10000
 return float((b*(1-f)+div)/(a*(1+f))-1)
def sign(vals):
 vals=[v for v in vals if abs(v)>1e-12];n=len(vals);k=min(sum(v>0 for v in vals),sum(v<0 for v in vals));return min(1.,2*sum(math.comb(n,j) for j in range(k+1))/2**n) if n else 1.
def ci(vals,block):
 if len(vals)<4:return None
 rng=random.Random(27122026);n=len(vals);out=[]
 for _ in range(10000):
  sample=[]
  while len(sample)<n:
   j=rng.randrange(n);sample.extend(vals[(j+k)%n] for k in range(block))
  out.append(st.mean(sample[:n]))
 out.sort();return [out[249],out[9749]]
res={};allrows=[]
for r in planned:
 v=dict(r)
 if r['eligible']:
  v['always_long_net']={str(f):net(r['entry'],r['exit'],f) for f in [10,25,50]}; v['strategy_net']={k:x if r['signal_long'] else 0 for k,x in v['always_long_net'].items()}
 allrows.append(v)
for period,which in [('dev',allrows[:8]),('eval',allrows[8:])]:
 valid=[r for r in which if r['eligible']];invalid=[r for r in which if not r['eligible']];res[period]={'opportunities':len(which),'eligible':len(valid),'ungraded':len(invalid),'trades':sum(r['signal_long'] for r in valid),'costs':{}}
 for cost in (10,25,50):
  if not valid:continue
  ss=[r['strategy_net'][str(cost)] for r in valid];bb=[r['always_long_net'][str(cost)] for r in valid];dd=[x-y for x,y in zip(ss,bb)];active=[s for s,r in zip(ss,valid) if r['signal_long']]; p=[sign(dd),sign(ss)]; ordered=sorted(range(2),key=lambda i:p[i]);holm=[0.,0.];holm[ordered[0]]=min(1.,2*p[ordered[0]]);holm[ordered[1]]=max(holm[ordered[0]],p[ordered[1]])
  res[period]['costs'][str(cost)]={'strategy_mean_per_slot':st.mean(ss),'matched_always_long_mean':st.mean(bb),'excess_mean':st.mean(dd),'strategy_compound':math.prod(1+x for x in ss)-1,'matched_compound':math.prod(1+x for x in bb)-1,'mean_trade_net':st.mean(active) if active else None,'positive_trades':sum(x>0 for x in active),'max_abs_trade_share':max(map(abs,active))/sum(map(abs,active)) if any(active) else None,'raw_two_sided_sign_p':p,'local_holm_two_endpoint':holm,'paired_excess_circular_block_2_ci_diagnostic':ci(dd,2),'paired_excess_circular_block_4_ci_diagnostic':ci(dd,4)}
 if valid:
  e=valid[0]['entry'];x=valid[-1]['exit'];req=sessions[sessions.index(e):sessions.index(x)+1];res[period]['continuous_buyhold_25bp']=net(e,x,25) if all(bar.get(t) for t in req) else None
out={'source_hashes':hashes,'stats':res,'rows':allrows,'limitations':'Retrospective fixed exploratory, publisher factual data assertion conditional but no consolidated/auction proof; dividends are accrued, no reinvestment; no holdout; sign/CI descriptive and unadjusted for entire historic search family; not proven alpha.'};(P/'calm_return_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(res,indent=2))
