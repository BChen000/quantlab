import urllib.request,urllib.parse,datetime,hashlib,pathlib,json,concurrent.futures
P=pathlib.Path('data');commit='8604d4911b896fb90f4d8fba039551558b19f3b9'
# All sources explicitly bounded before 2023; old Git commit predates embargo.
urls={
'calm-2017.csv':f'https://raw.githubusercontent.com/shikha-aggarwal/machine_learning/{commit}/datasets/stock_data/Stocks/calm.us.txt',
'sph-2017.csv':f'https://raw.githubusercontent.com/shikha-aggarwal/machine_learning/{commit}/datasets/stock_data/Stocks/sph.us.txt',
'egg-2008-2017.json':'https://api.bls.gov/publicAPI/v2/timeseries/data/APU0000708111?startyear=2008&endyear=2017',
'egg-2013-2022.json':'https://api.bls.gov/publicAPI/v2/timeseries/data/APU0000708111?startyear=2013&endyear=2022',
'weather-2004-2022.csv':'https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/national/time-series/110/tavg/1/0/2004-2022.csv',
}
def go(pair):
 name,url=pair;p=P/name
 try:
  assert not p.exists()
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'QuantLab private academic research/1.0'}),timeout=30) as r:
   assert r.status==200;data=r.read(5_000_001);assert len(data)<=5_000_000
  p.write_bytes(data);p.chmod(0o444)
  return {'name':name,'url':url,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
 except Exception as e:return {'name':name,'url':url,'error':type(e).__name__,'detail':str(e)[:150]}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:records=list(pool.map(go,urls.items()))
pathlib.Path('acquisition.json').write_text(json.dumps(records,indent=2))
print(json.dumps(records,indent=2))
