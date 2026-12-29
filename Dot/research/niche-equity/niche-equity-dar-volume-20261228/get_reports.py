from pathlib import Path
from bs4 import BeautifulSoup
import urllib.request,re,datetime as d,json,hashlib
base='https://esmis.nal.usda.gov';url=base+'/publication/livestock-slaughter';records={}
for i in range(4,9):
 s=urllib.request.urlopen(url+'?page='+str(i),timeout=20).read()
 for a in BeautifulSoup(s,'html.parser').select('a[href]'):
  try:dt=d.datetime.strptime(a.get_text(strip=True).lower().title(),'%b %d %Y-Txt').date()
  except ValueError:continue
  if d.date(2020,2,1)<=dt<=d.date(2022,10,31) and a['href'].startswith('/sites/default/release-files/'): records[dt.isoformat()]=base+a['href']
print('source reports',len(records),flush=True);res=[]
for ds,u in sorted(records.items()):
 dt=d.date.fromisoformat(ds)
 # No Q4 scoring. Download releases for Jan–Sep months only, which are Feb–Oct publication dates.
 if dt.month not in range(2,11):continue
 try:
  b=urllib.request.urlopen(u,timeout=20).read();Path(ds+'.txt').write_bytes(b);res.append(dict(date=ds,url=u,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b)));print(ds,len(b),flush=True)
 except Exception as e:res.append(dict(date=ds,url=u,error=str(e)));print(ds,e,flush=True)
Path('sources.json').write_text(json.dumps(res,indent=2))
