import urllib.request,urllib.parse,urllib.error,json,hashlib,pathlib,time
BASE='https://www.dolthub.com/api/v2/databases/post-no-preference/stocks/sql?'
ref='05qrg3dip9niomch5l4dm16u0p7qcdoo'
for sym in ('CALM','SPH'):
 for start,end in [('2018-01-01','2020-12-31'),('2021-01-01','2022-12-30')]:
  q=f"SELECT act_symbol,date,open,high,low,close,volume FROM ohlcv AS OF '{ref}' WHERE act_symbol='{sym}' AND date>='{start}' AND date<='{end}' ORDER BY date"
  try:
   url=BASE+urllib.parse.urlencode({'ref':'master','q':q,'limit':1000})
   a=urllib.request.urlopen(url,timeout=25).read(5_000_001);assert len(a)<=5_000_000
   j=json.loads(a);d=j['data'];rows=d['rows'];assert len(rows)>=400
   print(sym,start,'count',len(rows),'status',d['status'],'schema',d['columns'],flush=True)
   p=pathlib.Path('data')/f'{sym.lower()}-dolt-{start[:4]}-{end[:4]}.json';p.write_bytes(a);p.chmod(0o444)
   print('hash',hashlib.sha256(a).hexdigest(),flush=True)
  except urllib.error.HTTPError as e:print(sym,start,e.code,e.read(1000).decode('utf8','replace'),flush=True)
  except Exception as e:print(sym,start,type(e).__name__,str(e)[:150],flush=True)
  time.sleep(1)
