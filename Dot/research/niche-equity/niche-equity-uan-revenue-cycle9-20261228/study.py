import pathlib,json,csv,statistics as st,hashlib
P=pathlib.Path(__file__).parent
U=P.parent/'niche-equity-uan-cycle5-20261228'
src=json.loads((U/'results.json').read_text())
issuer={r['quarter']:r for r in csv.DictReader(open(U/'issuer.csv'))}
sales={r['quarter']:r for r in csv.DictReader(open(P/'sales.csv'))}
def local_sales(q,price=None):
 return float(sales[q]['ammonia_tons_thousands'])*(float(issuer[q]['ammonia']) if price is None else price)/1000
def total(q):return float(sales[q]['net_sales_m'])
out={}
for variant in ['strict','sensitivity']:
 rows=[]
 for r in src[variant]['rows']:
  q=r['quarter']; pre=f'{int(q[:4])-1}{q[4:]}'
  last=max((x for x in issuer.values() if x['release']<r['feature_date']),key=lambda x:x['release'])['quarter']
  delta=local_sales(pre,r['pred'])-local_sales(pre)
  rows.append(dict(quarter=q,feature_date=r['feature_date'],ammonia_pred=local_sales(pre,r['pred']),ammonia_base=local_sales(pre),ammonia_latest=local_sales(last),ammonia_actual=local_sales(q),total_pred=total(pre)+delta,total_base=total(pre),total_latest=total(last),total_actual=total(q)))
 def met(rr):
  o={'n':len(rr)}
  for t in ['ammonia','total']:
   for b in ['pred','base','latest']:
    o[t+'_'+b+'_mae']=st.mean(abs(v[t+'_'+b]-v[t+'_actual']) for v in rr)
   for b in ['base','latest']:
    o[t+'_wins_'+b]=sum(abs(v[t+'_pred']-v[t+'_actual'])<abs(v[t+'_'+b]-v[t+'_actual']) for v in rr)
  return o
 out[variant]={'rows':rows,'all':met(rows),'dev':met([r for r in rows if r['quarter']<'2022']),'eval':met([r for r in rows if r['quarter']>='2022'])}
out['input_sha256']={f:hashlib.sha256((U/f).read_bytes()).hexdigest() for f in ['issuer.csv','results.json']}
(P/'results.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:{x:v[x] for x in ['all','dev','eval']} for k,v in out.items() if k!='input_sha256'},indent=2))

