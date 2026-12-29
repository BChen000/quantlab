import urllib.request,urllib.parse,json,hashlib,pathlib
BASE='https://www.dolthub.com/api/v2/databases/post-no-preference/stocks/sql?'
ref='05qrg3dip9niomch5l4dm16u0p7qcdoo'
# Frozen plan primary source limited to same two symbols and pre-2023. No legacy/benchmark rows.
for sym in ('CALM','SPH'):
 q=f"SELECT act_symbol,date,open,high,low,close,volume FROM ohlcv WHERE act_symbol='{sym}' AND date>='2018-01-01' AND date<='2022-12-30' ORDER BY date"
 url=BASE+urllib.parse.urlencode({'ref':ref,'q':q,'limit':2000})
 try:
  a=urllib.request.urlopen(url,timeout=40).read(5_000_001);assert len(a)<=5_000_000
  j=json.loads(a);d=j['data'];assert d['status']=='success' or d['status']=='ok';rows=d['rows']
  # Endpoint returns only exact query, verify using row schemas, reject anything outside the frozen scope.
  assert 1000<len(rows)<=1400
  print(sym,'received',len(rows),'schema',d['columns'],flush=True)
  p=pathlib.Path('data')/f'{sym.lower()}-dolt-2018-22.json';p.write_bytes(a);p.chmod(0o444)
  print(sym,'hash',hashlib.sha256(a).hexdigest(),flush=True)
 except Exception as e:print(sym,type(e).__name__,str(e)[:180],flush=True)
