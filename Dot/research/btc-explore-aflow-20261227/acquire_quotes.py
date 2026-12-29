import urllib.request,urllib.parse,pathlib,hashlib,json,gzip,datetime,concurrent.futures,os
root=pathlib.Path("quotes");root.mkdir(exist_ok=True)
class Redirect(urllib.request.HTTPRedirectHandler):
 def __init__(self,p):self.path=p;self.count=0
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  u=urllib.parse.urlsplit(newurl)
  if self.count or u.scheme!="https" or u.hostname!="s3.us-east-1.wasabisys.com" or u.port not in (None,443) or u.username or u.password or u.path!="/datasets.tardis.dev"+self.path:raise ValueError("unexpected redirect")
  self.count+=1
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def download(m):
 day=f"2024-{m:02}-01"; path=f"/v1/kraken/quotes/2024/{m:02}/01/XBT-USD.csv.gz"; target=root/(day+".csv.gz"); part=root/(day+".part")
 if target.exists():raise ValueError("immutable")
 try:
  h=hashlib.sha256();size=0
  with urllib.request.build_opener(Redirect(path)).open("https://datasets.tardis.dev"+path,timeout=25) as r,part.open("xb") as f:
   if r.status!=200:raise ValueError("status")
   while chunk:=r.read(65536):
    size+=len(chunk)
    if size>80*1024*1024:raise ValueError("size")
    f.write(chunk);h.update(chunk)
  with gzip.open(part,"rb") as f:
   total=0
   while chunk:=f.read(1048576):
    total+=len(chunk)
    if total>1024*1024*1024:raise ValueError("decompressed cap")
  part.rename(target);target.chmod(0o444)
  return dict(day=day,status=200,sha256=h.hexdigest(),bytes=size,url="https://datasets.tardis.dev"+path,acquired_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 except Exception as e:
  if part.exists():part.unlink()
  return dict(day=day,status="failed",reason=type(e).__name__,http_code=getattr(e,"code",None))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:
 for row in e.map(download,range(1,13)):
  print(json.dumps(row),flush=True)
  with open("quote-acquisition.jsonl","a") as f:f.write(json.dumps(row)+"\n")

