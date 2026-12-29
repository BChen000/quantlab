from pathlib import Path
from datetime import datetime,date
from concurrent.futures import ThreadPoolExecutor
import urllib.request, urllib.parse, hashlib, re,json,time
from bs4 import BeautifulSoup
root='https://www.ams.usda.gov'
opts={'User-Agent':'Mozilla/5.0 QuantLab historical academic research'}
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers=opts),timeout=25) as f: return f.read()
records={}
for year in (2020,2021,2022):
 url=root+f'/services/transportation-analysis/gtr/archive-{year}'
 try:
  raw=fetch(url)
 except Exception as e: print('archive fail',year,e,flush=True);continue
 Path(f'index-{year}.html').write_bytes(raw)
 for a in BeautifulSoup(raw,'html.parser').select('a[href]'):
  txt=a.get_text(' ',strip=True)
  m=re.search(r'([A-Za-z]+\s+\d{1,2},?\s+20(?:20|21|22))\s*\(pdf\)',txt,re.I)
  if not m: continue
  try:d=datetime.strptime(m[1].replace(',',''),'%B %d %Y').date()
  except ValueError:continue
  if date(2020,1,1)<=d<=date(2022,9,30):
   pdfurl=urllib.parse.urljoin(root,a['href']); assert urllib.parse.urlparse(pdfurl).hostname=='www.ams.usda.gov'; records[d.isoformat()]=pdfurl
 print('archive',year,'total records',len(records),flush=True)
Path('sources.json').write_text(json.dumps(records,indent=2,sort_keys=True))
def acquire(pair):
 ds,url=pair
 try:
  p=Path(ds+'.pdf');raw=p.read_bytes() if p.exists() else fetch(url); assert raw[:5]==b'%PDF-';p.write_bytes(raw); print(ds,len(raw),flush=True);return dict(date=ds,url=url,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
 except Exception as e: print(ds,'FAIL',repr(e),flush=True);return dict(date=ds,url=url,error=repr(e))
with ThreadPoolExecutor(max_workers=3) as e:results=list(e.map(acquire,sorted(records.items())))
Path('acquisition.json').write_text(json.dumps(results,indent=2))
