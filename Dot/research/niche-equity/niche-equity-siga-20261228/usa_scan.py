import json,urllib.request,pathlib
D=pathlib.Path(__file__).parent
url='https://api.usaspending.gov/api/v2/search/spending_by_transaction/'
for label,term in [('siga','SIGA TECHNOLOGIES'),('meridian','MERIDIAN MEDICAL TECHNOLOGIES')]:
 allrows=[]
 for page in range(1,100):
  payload={'filters':{'time_period':[{'start_date':'2008-01-01','end_date':'2022-12-31'}],'recipient_search_text':[term],'award_type_codes':['A','B','C','D']},'fields':['Award ID','Mod','Recipient Name','Action Date','Transaction Amount','Awarding Agency','Awarding Sub Agency','Award Type','Transaction Description','Action Type','Issued Date'],'page':page,'limit':100,'sort':'Action Date','order':'asc'}
  req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','User-Agent':'QuantLab research'});r=json.load(urllib.request.urlopen(req,timeout=30)); rows=r['results'];assert all('2008-01-01'<=x['Action Date'][:10]<='2022-12-31' for x in rows); allrows.extend(rows)
  if not r['page_metadata'].get('hasNext'): break
 else: raise RuntimeError('pagination cap')
 print(label,len(allrows),len(set(x['Award ID'] for x in allrows))); (D/f'usa_{label}_actions.json').write_text(json.dumps(allrows,indent=2))
