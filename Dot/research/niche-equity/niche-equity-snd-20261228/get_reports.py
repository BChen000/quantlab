import urllib.request as u,urllib.parse as p,re,json,hashlib
from bs4 import BeautifulSoup as B
from pathlib import Path
from datetime import datetime
base='https://www.eia.gov/petroleum/drilling/archive/';r=[]
for y in (2020,2021,2022):
 for m in (4,7,10):
  url=base+f'{y}/{m:02d}/';key=f'{y}-{m:02d}'
  try:
   f=u.urlopen(url,timeout=20);html=f.read();s=B(html,'html.parser');t=s.get_text(' ',strip=True);release=datetime.strptime(re.search(r'Release Date: ([A-Za-z]+ \d{1,2}, \d{4})',t).group(1),'%B %d, %Y').date().isoformat();assert release.startswith(key)
   links=[a['href'] for a in s.select('a[href]') if 'DUC data (aggregated by region)' in a.get_text(strip=True)]; assert len(links)==1
   x=p.urljoin(f.geturl(),links[0]);assert x.startswith(url);b=u.urlopen(x,timeout=20).read(); assert b[:2]==b'PK';Path(key+'.xlsx').write_bytes(b);Path(key+'.html').write_bytes(html);r.append(dict(key=key,release=release,url=x,index=url,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b)));print(key, release, len(b),flush=True)
  except Exception as e:r.append(dict(key=key,error=str(e)));print(key,e,flush=True)
Path('sources.json').write_text(json.dumps(r,indent=2))
