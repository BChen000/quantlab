import pathlib,hashlib,json,csv,re,datetime as dt,statistics as st
P=pathlib.Path(__file__).parent
m={}
a=json.loads((P/'sources.json').read_text())
for x in a:
 if 'error' in x:continue
 k=x['month']; p=P/(k+'.pdf'); assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256']
 s=(P/(k+'.txt')).read_text()
 d=dt.datetime.strptime(re.search(r'Release:\s*([A-Za-z]+ \d{1,2}, \d{4})',s).group(1),'%B %d, %Y').date()
 assert d.strftime('%b %Y')==x['release_month']
 ym=dt.datetime.strptime(k,'%Y-%m')
 assert re.search(r'Win Revenue Summary\s*[–-]\s*'+ym.strftime('%B %Y'),s)
 block=s.split('Clark County',1)[1].split('Washoe County',1)[0]
 v={}
 for name in ['North Las Vegas','Boulder Strip','Balance of County']:
  val=re.search(r'^'+name+r'\s+(-?[\d,]+)',block,re.M)
  assert val,k+name
  v[name]=int(val.group(1).replace(',',''))
 m[k]={'date':str(d),'regions':v,'sum':sum(v.values())}
q={x['quarter']:x for x in csv.DictReader(open(P/'issuer.csv'))}
rows=[];excluded=[]
for k,v in q.items():
 if k<'2019':continue
 year=int(k[:4]);n=int(k[-1]);prev=f'{year-1}Q{n}'
 mos=[f'{y}-{mo:02}' for y in [year-1,year] for mo in [3*n-2,3*n-1]]
 if not all(z in m for z in mos):excluded.append([k,'missing']);continue
 feature=max(m[z]['date'] for z in mos[2:]); b=q[prev]
 if not b['release']<feature<v['release']:excluded.append([k,'date']);continue
 denom=sum(m[z]['sum'] for z in mos[:2]);num=sum(m[z]['sum'] for z in mos[2:])
 if denom==0:excluded.append([k,'zero denominator']);continue
 base=float(b['revenue_m']);actual=float(v['revenue_m'])
 last=float(max((r for r in q.values() if r['release']<feature),key=lambda r:r['release'])['revenue_m'])
 rows.append(dict(quarter=k,base=base,actual=actual,latest=last,pred=base*num/denom,feature=feature,release=v['release'],lead_days=(dt.date.fromisoformat(v['release'])-dt.date.fromisoformat(feature)).days,num=num,denom=denom))
def met(rr):
 e=lambda key:st.mean(abs(r[key]-r['actual']) for r in rr)
 return {'n':len(rr),'mae_base':e('base'),'mae_latest':e('latest'),'mae_model':e('pred'),'wins_base':sum(abs(r['pred']-r['actual'])<abs(r['base']-r['actual']) for r in rr),'wins_latest':sum(abs(r['pred']-r['actual'])<abs(r['latest']-r['actual']) for r in rr)}
out={'months':m,'rows':rows,'excluded':excluded,'all':met(rows),'dev':met([r for r in rows if r['quarter']<'2022']),'eval':met([r for r in rows if r['quarter']>='2022']),'shutdown_diagnostic':met([r for r in rows if r['quarter'] not in ('2020Q2','2021Q2')])}
(P/'results.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:out[k] for k in ['all','dev','eval','shutdown_diagnostic','excluded']},indent=2))

