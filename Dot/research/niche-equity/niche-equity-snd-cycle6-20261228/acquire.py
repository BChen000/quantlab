import requests,pathlib,hashlib,datetime as dt,json,time
from bs4 import BeautifulSoup
P=pathlib.Path(__file__).parent
s=requests.Session()
s.headers['User-Agent']='QuantLab historical data research'
out=[]
for y in range(2018,2023):
 for q in range(1,5):
  if y==2022 and q==4: continue
  yy=y+(q==4); mm=q*3+1 if q<4 else 1
  url=f'https://www.eia.gov/petroleum/drilling/archive/{yy}/{mm:02}/'
  index=f'{y}Q{q}'
  try:
   r=s.get(url,timeout=30); r.raise_for_status()
   soup=BeautifulSoup(r.content,'html.parser')
   container=soup.select_one('.release-dates .date')
   date=dt.datetime.strptime(container.get_text(strip=True),'%B %d, %Y').date()
   assert (date.year,date.month)==(yy,mm) and date.isoformat()<'2023-01-01'
   a=soup.find('a',href='xls/duc-data.xlsx'); assert a
   xl=s.get(url+a['href'],timeout=30); xl.raise_for_status()
   assert xl.content[:2]==b'PK'
   (P/(index+'.html')).write_bytes(r.content);(P/(index+'.xlsx')).write_bytes(xl.content)
   out.append(dict(quarter=index,date=date.isoformat(),url=url,xlsx=url+a['href'],sha256=hashlib.sha256(xl.content).hexdigest(),html_sha256=hashlib.sha256(r.content).hexdigest()))
   print(index,date,flush=True)
  except Exception as e: out.append(dict(quarter=index,error=str(e)));print(index,e,flush=True)
  (P/'sources.json').write_text(json.dumps(out,indent=2));time.sleep(.2)

