import json,pathlib,math,statistics
P=pathlib.Path(__file__).parent;R=P.parent
def load(folder,file='results.json'): return json.loads((R/folder/file).read_text())
items=[]
def sign(name,err):
 w=sum(x<0 for x in err);l=sum(x>0 for x in err);n=w+l
 p=sum(math.comb(n,k) for k in range(w,n+1))/(2**n) if n else 1
 items.append(dict(comparison=name,wins=w,losses=l,ties=len(err)-n,raw_iid_sign_p=p,mean_error_improvement=-statistics.mean(err)))
def scores(name,rows,pred,base,actual):
 sign(name,[abs(r[pred]-r[actual])-abs(r[base]-r[actual]) for r in rows])
calm=load('niche-equity-calm-cycle5-20261228','wholesale_scores.json')['rows']
for target in ['revenue','gp']:
 for model in ['E1','E2','W1']:
  for base in ['B0','B1','B2','B3']:
   rr=[x[target] for x in calm if all(k in x[target]['forecast'] for k in [model,base,'B3'])]
   sign(f'CALM/{target}/{model}/{base}',[abs(x['forecast'][model]-x['actual'])-abs(x['forecast'][base]-x['actual']) for x in rr])
  if model in ['E2','W1']:
   rr=[x[target] for x in calm if all(k in x[target]['forecast'] for k in [model,'E1','B3'])]
   sign(f'CALM/{target}/{model}/E1',[abs(x['forecast'][model]-x['actual'])-abs(x['forecast']['E1']-x['actual']) for x in rr])
spec=load('niche-equity-calm-cycle5-20261228','specialty_scores.json')['rows']
rr=[x['revenue'] for x in spec if 'S1' in x['revenue']['forecast']]
sign('CALM/revenue/S1/E1',[abs(x['forecast']['S1']-x['actual'])-abs(x['forecast']['E1']-x['actual']) for x in rr])
u=load('niche-equity-uan-cycle5-20261228')
l=load('niche-equity-lxu-cycle7-20261228')
ur=load('niche-equity-uan-revenue-cycle9-20261228')
for label,d in [('UAN-price',u),('LXU-price',l)]:
 for v in ['strict','sensitivity']:
  for b in ['base','latest']:scores(f'{label}/{v}/{b}',d[v]['rows'],'pred',b,'actual')
for v in ['strict','sensitivity']:
 for t in ['ammonia','total']:
  for b in ['base','latest']:scores(f'UAN-revenue/{v}/{t}/{b}',ur[v]['rows'],t+'_pred',t+'_'+b,t+'_actual')
for label,folder in [('SND','niche-equity-snd-cycle6-20261228'),('RRR','niche-equity-rrr-cycle8-20261228')]:
 d=load(folder)
 for b in ['base','latest']:scores(f'{label}/{b}',d['rows'],'pred',b,'actual')
d=load('niche-equity-dar-volume-20261228')
sign('DAR-volume/seasonal',[r['model_abs_error_pp']-r['seasonal_error_pp'] for r in d['rows']])
items.sort(key=lambda r:r['raw_iid_sign_p']);prev=0
for i,x in enumerate(items):
 prev=max(prev,min(1,(len(items)-i)*x['raw_iid_sign_p']));x['holm_iid_diagnostic']=prev
out={'note':'Retrospective error-sign summaries, iid p-values are descriptive only; Holm family covers explicit Cycle 5–9 model-vs-baseline full-window comparisons, not earlier project search or subset analyses. Quarter and issuer outcomes dependent. No inferential promotion. Data-blocked and n=1 cases excluded from inference, fully logged separately.','comparisons':items}
(P/'cross_family_error_diagnostics.json').write_text(json.dumps(out,indent=2))
print(len(items),json.dumps(items[:8],indent=2))

