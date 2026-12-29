import pathlib, subprocess,json,hashlib,datetime as dt,re,time
from bs4 import BeautifulSoup
from urllib.parse import urljoin
P=pathlib.Path(__file__).parent
base='https://www.gaming.nv.gov'
url=base+'/about-us/abbreviated-revenue-release-arr/'
get=lambda u:subprocess.check_output(['curl','-fLsS','--max-time','30',u])
s=BeautifulSoup(get(url),'html.parser')
out=[]
for y in range(2018,2023):
 for q in range(1,5):
  if y==2022 and q==4:continue
  for mo in [3*q-2,3*q-1]:
   k=f'{y}-{mo:02}'
   try:
    release_month=dt.date(y,mo+1,1).strftime('%b %Y')
    tabs=[t for t in s.find_all('table') if t.caption and t.caption.get_text(strip=True)==f'{y} Abbreviated Revenue Release']
    assert len(tabs)==1
    rows=[r for r in tabs[0].find_all('tr') if r.td and r.td.get_text(strip=True)==release_month]
    assert len(rows)==1
    loc=urljoin(base,rows[0].find('a')['href'])
    assert loc.startswith(base+'/') and loc.endswith('.pdf')
    r=get(loc); assert r[:4]==b'%PDF'
    (P/(k+'.pdf')).write_bytes(r)
    out.append(dict(month=k,release_month=release_month,url=loc,sha256=hashlib.sha256(r).hexdigest()))
    print(k,flush=True)
   except Exception as e: out.append(dict(month=k,error=str(e)));print(k,e,flush=True)
   (P/'sources.json').write_text(json.dumps(out,indent=2));time.sleep(.1)

