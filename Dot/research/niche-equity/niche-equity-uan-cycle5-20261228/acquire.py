import requests, pathlib, re, json, hashlib, datetime, time
from bs4 import BeautifulSoup
from urllib.parse import urljoin
P=pathlib.Path(__file__).parent
base='https://esmis.nal.usda.gov'
session=requests.Session()
session.headers['User-Agent']='QuantLab independent historical agricultural research'
out=[]
for y in range(2018,2023):
 for m in range(1,13):
  if y==2022 and m>9: continue
  ym=f'{y}-{m:02}'
  slug='illinois-production-cost-report-bi-weekly'+('-gxgr210' if ym>='2022-03' else '')
  url=f'{base}/publication/{slug}?date={ym}'
  try:
   resp=session.get(url,timeout=25); resp.raise_for_status()
   soup=BeautifulSoup(resp.text,'html.parser')
   rows=[]
   for tr in soup.select('tr'):
    td=tr.select_one('td[headers="view-release-date-table-column"] time')
    a=tr.select_one('td[headers="view-release-files-table-column"] a')
    if td and a and td['datetime'].startswith(ym):
     rows.append((td['datetime'][:10], urljoin(base,a['href'])))
   if not rows: raise ValueError('no dated archive rows')
   date,loc=max(rows)
   assert date<'2023-01-01' and loc.startswith(base+'/sites/default/release-files/')
   r=session.get(loc,timeout=30); r.raise_for_status()
   path=P/(date+('.pdf' if loc.lower().endswith('.pdf') else '.txt')); path.write_bytes(r.content)
   out.append(dict(month=ym,date=date,archive=url,file_url=loc,file=path.name,sha256=hashlib.sha256(r.content).hexdigest()))
   print(ym,date,path.name,flush=True)
  except Exception as ex:
   out.append(dict(month=ym,error=str(ex))); print(ym,ex,flush=True)
  (P/'acquisition.json').write_text(json.dumps(out,indent=2))
  time.sleep(.12)

