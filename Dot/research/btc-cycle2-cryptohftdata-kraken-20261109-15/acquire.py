import urllib.request,urllib.parse,datetime,pathlib,hashlib,json,time,sys
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kw):raise ValueError("unexpected redirect")
op=urllib.request.build_opener(NoRedirect())
for day in range(9,16):
 for hour in range(24):
  key=f"kraken_spot/2026-11-{day:02}/{hour:02}/BTC_USD_trades.parquet"
  p=pathlib.Path("data")/f"2026-11-{day:02}T{hour:02}.parquet";tmp=p.with_suffix(".part")
  if p.exists():raise RuntimeError("immutable existing")
  row={"key":key,"file":p.name}
  try:
   h=hashlib.sha256();n=0;used=sum(f.stat().st_size for f in p.parent.glob("*.parquet"))
   with op.open("https://api.cryptohftdata.com/v1/download?"+urllib.parse.urlencode({"file":key}),timeout=30) as r,tmp.open("wb") as f:
    if r.status!=200:raise ValueError("unexpected status")
    while chunk:=r.read(65536):
     n+=len(chunk)
     if n>20*1024*1024 or used+n>500*1024*1024:raise ValueError("size cap")
     h.update(chunk);f.write(chunk)
   with tmp.open("rb") as f:
    if f.read(4)!=b"PAR1":raise ValueError("not parquet")
    f.seek(-4,2)
    if f.read(4)!=b"PAR1":raise ValueError("truncated parquet")
   tmp.rename(p);p.chmod(0o444);row.update(status=200,bytes=n,sha256=h.hexdigest())
  except Exception as exc:
   if tmp.exists():tmp.unlink()
   row.update(status=getattr(exc,"code",None),error=type(exc).__name__)
  row["utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
  with open("acquisition.jsonl","a") as f:f.write(json.dumps(row,sort_keys=True)+"\n")
  print(json.dumps(row,sort_keys=True),flush=True)
  if row["status"]!=200:sys.exit(1)
  time.sleep(1.1)
