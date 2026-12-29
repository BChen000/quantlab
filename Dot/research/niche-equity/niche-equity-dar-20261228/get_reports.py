import urllib.request, urllib.error,hashlib,re,csv,io,json,calendar
from datetime import date,timedelta,datetime
from pathlib import Path
from bs4 import BeautifulSoup
root='https://esmis.nal.usda.gov';records=[]
def fetch(url):return urllib.request.urlopen(url,timeout=20).read()
for yy,mm in [(y,m) for y in (2020,2021,2022) for m in range(1,13) if y<2022 or m<=6]:
 d=date(yy,mm,calendar.monthrange(yy,mm)[1]);attempts=[];found=False
 for lag in range(7):
  dt=d-timedelta(days=lag)
  if dt.weekday()>=5:continue
  s=dt.isoformat();u=root+'/publication/tallow-protein-report/'+s
  try:
   index=fetch(u); soup=BeautifulSoup(index,'html.parser'); a=[a['href'] for a in soup.select('a[href]') if a.get_text(strip=True).upper()=='NW_LS902.TXT']; assert len(a)==1, f'Expected 1 source, {len(a)}'
   # Select first archived file in reverse date order BEFORE reading rows.
   assert a[0].startswith('/sites/default/release-files/');url=root+a[0];b=fetch(url)
   h=next(csv.reader(io.StringIO(b.decode('latin-1')))); assert h[0].strip()=='NW_LS902' and datetime.strptime(h[1],'%a %b %d %Y').date()==dt
   Path(s+'.html').write_bytes(index);Path(s+'.txt').write_bytes(b)
   records.append(dict(month=f'{yy}-{mm:02d}',date=s,index=u,url=url,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),attempts=attempts));print(s,len(b),flush=True); found=True;break
  except Exception as e:
   attempts.append((s,str(e)))
 if not found: records.append(dict(month=f'{yy}-{mm:02d}',attempts=attempts,error='no original report'));print('MISSING',yy,mm,attempts,flush=True)
Path('acquisition.json').write_text(json.dumps(records,indent=2))
