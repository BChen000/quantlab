import pathlib,json,datetime as dt,csv,hashlib,statistics as st
import openpyxl
P=pathlib.Path(__file__).parent
a=json.loads((P/'sources.json').read_text())
features={}
for x in a:
 if 'error' in x: continue
 quarter=x['quarter']; y=int(quarter[:4]); q=int(quarter[-1])
 p=P/(quarter+'.xlsx')
 assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256']
 w=openpyxl.load_workbook(p,read_only=True,data_only=True)
 rows=list(w['Data'].values)
 cols=[i for i,v in enumerate(rows[3]) if v=='Completed']
 assert len(cols)==8 and rows[2][cols[-1]-1]=='DPR Regions'
 months=[(y,m) for m in range(q*3-2,q*3+1)]
 vals={}
 for r in rows[4:]:
  if isinstance(r[0],dt.datetime) and (r[0].year,r[0].month) in months:
   assert all(type(r[i]) in (int,float) and r[i]>=0 for i in cols)
   assert abs(sum(r[i] for i in cols[:-1])-r[cols[-1]])<1e-7
   assert r[0].date().isoformat() not in vals
   vals[r[0].date().isoformat()]=r[cols[-1]]
 assert len(vals)==3,quarter
 features[quarter]={'completions':sum(vals.values()),'months':vals,'release':x['date']}
issuer={x['quarter']:x for x in csv.DictReader(open(P/'issuer.csv'))}
rows=[]; excluded=[]
for k,v in issuer.items():
 if k<'2019':continue
 b=f'{int(k[:4])-1}{k[4:]}'
 if k not in features or b not in features: excluded.append((k,'missing data')); continue
 d=features[k]['release']
 if not issuer[b]['release']<d<v['release']: excluded.append((k,'late date'));continue
 latest=max((x for x in issuer.values() if x['release']<d),key=lambda x:x['release'])
 base=float(issuer[b]['tons_thousands']); actual=float(v['tons_thousands']); last=float(latest['tons_thousands'])
 pred=base*features[k]['completions']/features[b]['completions']
 rows.append(dict(quarter=k,release=d,issuer_date=v['release'],lead_days=(dt.date.fromisoformat(v['release'])-dt.date.fromisoformat(d)).days,actual=actual,latest=last,base=base,pred=pred))
def met(rr):
 e=lambda k:st.mean(abs(r[k]-r['actual']) for r in rr)
 return {'n':len(rr),'mae_seasonal':e('base'),'mae_latest':e('latest'),'mae_model':e('pred'),'wins_seasonal':sum(abs(r['pred']-r['actual'])<abs(r['base']-r['actual']) for r in rr),'wins_latest':sum(abs(r['pred']-r['actual'])<abs(r['latest']-r['actual']) for r in rr),'direction':sum((r['pred']>r['base'])==(r['actual']>r['base']) for r in rr)}
out={'features':features,'rows':rows,'excluded':excluded,'all':met(rows),'dev':met([r for r in rows if r['quarter']<'2022']),'eval':met([r for r in rows if r['quarter']>='2022'])}
(P/'results.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:out[k] for k in ['all','dev','eval','excluded']},indent=2))

