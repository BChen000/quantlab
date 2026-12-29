import pathlib,json,csv,statistics as st,hashlib
P=pathlib.Path(__file__).parent
F=P.parent/'niche-equity-uan-cycle5-20261228'/'results.json'
m=json.loads(F.read_text())['months']
a={r['quarter']:r for r in csv.DictReader(open(P/'issuer.csv'))}
out={}
for guard in ['strict','sensitivity']:
 rows=[]; excluded=[]
 for k,v in a.items():
  if k<'2020': continue
  year=int(k[:4]); quarter=int(k[-1]); prev=f'{year-1}Q{quarter}'
  if v['scope']!='ag' or a[prev]['scope']!='ag':
   excluded.append([k,'non-comparable consolidated product scope']);continue
  months=[f'{y}-{mo:02}' for y in [year-1,year] for mo in range(3*quarter-2,3*quarter+1)]
  if any(not m[z][guard] for z in months):
   excluded.append([k,'archive date mismatch']);continue
  feature=max(m[z]['date'] for z in months[3:])
  assert a[prev]['release']<feature<v['release']
  l=max((r for r in a.values() if r['scope']=='ag' and r['release']<feature),key=lambda r:r['release'])
  base=float(a[prev]['ammonia']); latest=float(l['ammonia']); actual=float(v['ammonia'])
  pred=base+st.mean(m[z]['value'] for z in months[3:])-st.mean(m[z]['value'] for z in months[:3])
  rows.append(dict(quarter=k,base=base,latest=latest,actual=actual,pred=pred,feature=feature,release=v['release']))
 e=lambda key:st.mean(abs(r[key]-r['actual']) for r in rows)
 out[guard]={'n':len(rows),'mae_baseline':e('base'),'mae_latest':e('latest'),'mae_model':e('pred'),'wins_base':sum(abs(r['pred']-r['actual'])<abs(r['base']-r['actual']) for r in rows),'wins_latest':sum(abs(r['pred']-r['actual'])<abs(r['latest']-r['actual']) for r in rows),'rows':rows,'excluded':excluded}
out['inputs_sha256']=hashlib.sha256(F.read_bytes()).hexdigest()
(P/'results.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:{x:v[x] for x in ['n','mae_baseline','mae_latest','mae_model','wins_base','wins_latest','excluded']} for k,v in out.items() if isinstance(v,dict)},indent=2))

