import pathlib, json, re, csv, datetime as dt, statistics as st, hashlib
P=pathlib.Path(__file__).parent
a=json.loads((P/'acquisition.json').read_text())
m={}
for x in a:
 if 'file' not in x: continue
 date=dt.date.fromisoformat(x['date'])
 s=(P/(x['date']+'.txt')).read_text()
 assert hashlib.sha256((P/x['file']).read_bytes()).hexdigest()==x['sha256']
 if x['file'].endswith('.pdf') and re.search(r'Report for\s+(\d+/\d+/\d+)',s):
  d=dt.datetime.strptime(re.search(r'Report for\s+(\d+/\d+/\d+)',s).group(1),'%m/%d/%Y').date()
 else:
  mm=re.search(r'\b([A-Za-z]{3,9} \d{1,2}, \d{4})\b',s)
  if not mm: raise ValueError(x['file'])
  try: d=dt.datetime.strptime(mm.group(1),'%b %d, %Y').date()
  except: d=dt.datetime.strptime(mm.group(1),'%B %d, %Y').date()
 if x['date']=='2022-07-28':
  value=1392.67 # visual row verified in archived PDF render
 else:
  mm=re.search(r'Anhydrous ammonia\b[\s\S]{0,250}?(\d+\.\d{2})\s*-\s*(\d+\.\d{2})\s+(\d+\.\d{2})',s,re.I)
  if not mm: raise ValueError(x['file'])
  lo,hi,value=map(float,mm.groups()); assert lo<=value<=hi,x['file']
 m[x['month']]={'date':str(date),'embedded':str(d),'value':value,'strict':date==d,'sensitivity':0<=(date-d).days<=1 and date.month==d.month}
q={x['quarter']:x for x in csv.DictReader(open(P/'issuer.csv'))}
def run(guard):
 rows=[]; excluded=[]
 for quarter,v in q.items():
  year=int(quarter[:4]); n=int(quarter[-1]); prev=f'{year-1}Q{n}'
  if year<2020: continue
  mos=[f'{y}-{month:02}' for y in (year-1,year) for month in range(3*n-2,3*n+1)]
  missing=[z for z in mos if z not in m or not m[z][guard]]
  if missing: excluded.append({'quarter':quarter,'missing':missing});continue
  feat=max(m[z]['date'] for z in mos[3:])
  prior=q[prev]; assert prior['release'] < feat < v['release']
  last=max((a for a in q.values() if a['release']<feat),key=lambda a:a['release'])
  base=float(prior['ammonia']); actual=float(v['ammonia']); latest=float(last['ammonia'])
  delta=st.mean(m[z]['value'] for z in mos[3:])-st.mean(m[z]['value'] for z in mos[:3])
  pred=base+delta
  rows.append(dict(quarter=quarter,feature_date=feat,issuer_date=v['release'],lead_days=(dt.date.fromisoformat(v['release'])-dt.date.fromisoformat(feat)).days,base=base,latest=latest,pred=pred,actual=actual,delta=delta))
 def metrics(rr):
  if not rr: return None
  e=lambda k:st.mean(abs(r[k]-r['actual']) for r in rr)
  return {'n':len(rr),'mae_seasonal':e('base'),'mae_latest':e('latest'),'mae_model':e('pred'),'wins_seasonal':sum(abs(r['pred']-r['actual'])<abs(r['base']-r['actual']) for r in rr),'wins_latest':sum(abs(r['pred']-r['actual'])<abs(r['latest']-r['actual']) for r in rr),'direction':sum((r['delta']>0)==(r['actual']>r['base']) for r in rr)}
 return {'rows':rows,'excluded':excluded,'all':metrics(rows),'dev':metrics([r for r in rows if r['quarter']<'2022']),'eval':metrics([r for r in rows if r['quarter']>='2022'])}
out={'months':m,'strict':run('strict'),'sensitivity':run('sensitivity')}
(P/'results.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:{x:v[x] for x in ['all','dev','eval','excluded']} for k,v in out.items() if k!='months'},indent=2))

