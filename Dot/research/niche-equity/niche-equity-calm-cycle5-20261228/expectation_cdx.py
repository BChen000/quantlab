import urllib.request,urllib.parse,json,time
from pathlib import Path
urls=['www.zacks.com/stock/quote/CALM/earnings-estimates','www.zacks.com/stock/quote/CALM/earnings-announcements','finance.yahoo.com/quote/CALM/analysis','www.marketbeat.com/stocks/NASDAQ/CALM/earnings/','www.earningswhispers.com/stocks/calm','stockanalysis.com/stocks/calm/forecast/']
results=[]
for p in urls:
 q=urllib.parse.urlencode({'url':p,'from':'2019','to':'2022','output':'json','filter':'statuscode:200','fl':'timestamp,original,statuscode','collapse':'timestamp:6'})
 u='https://web.archive.org/cdx/search/cdx?'+q
 try:
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'QuantLab historical expectation research'}),timeout=12) as r:
   body=json.loads(r.read(500000)); assert all(row[0][:4] in ('2019','2020','2021','2022') for row in body[1:])
   results.append({'url':p,'cdx_url':u,'records':body})
 except Exception as e:results.append({'url':p,'cdx_url':u,'error':str(e)})
 print(results[-1],flush=True);time.sleep(.5)
Path('expectation_archive_metadata.json').write_text(json.dumps(results,indent=2))
