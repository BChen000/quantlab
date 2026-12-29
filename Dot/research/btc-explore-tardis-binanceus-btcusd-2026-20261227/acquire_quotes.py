import time, urllib.request, urllib.parse, pathlib, hashlib, json, gzip, sys, datetime
MAX=128*1024*1024; TOTAL=1024*1024*1024
class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self,p):self.path=p;self.count=0
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlsplit(newurl)
        if self.count or u.scheme!="https" or u.hostname!="s3.us-east-1.wasabisys.com" or u.port not in (None,443) or u.username or u.password or u.path!="/datasets.tardis.dev"+self.path:
            raise ValueError("unexpected redirect")
        self.count+=1
        return super().redirect_request(req,fp,code,msg,headers,newurl)
for month in map(int,sys.argv[2:]):
    year=int(sys.argv[1]);assert year==2026 and 5<=month<=12
    kind=sys.argv[0].split("_")[-1].split(".")[0];assert kind in ("trades","quotes")
    day=f"{year}-{month:02}-01";path=f"/v1/binance-us/{kind}/{year}/{month:02}/01/BTCUSD.csv.gz"
    file=pathlib.Path("data")/(day+"-"+kind+".csv.gz");part=file.with_suffix(".part")
    if file.exists():raise RuntimeError("immutable existing file")
    try:
        h=hashlib.sha256();size=0;existing=sum(f.stat().st_size for f in file.parent.glob("*.csv.gz"))
        opener=urllib.request.build_opener(Redirect(path))
        with opener.open("https://datasets.tardis.dev"+path,timeout=30) as r, part.open("wb") as f:
            status=r.status
            if status!=200:raise ValueError("non-200")
            while chunk:=r.read(65536):
                size+=len(chunk)
                if size>MAX or existing+size>TOTAL:raise ValueError("size limit")
                f.write(chunk);h.update(chunk)
        with gzip.open(part,"rb") as f:
            decompressed=0
            while chunk:=f.read(1024*1024):
                decompressed+=len(chunk)
                if decompressed>1024*1024*1024:raise ValueError("decompressed cap")
        part.rename(file);file.chmod(0o444)
        row={"day":day,"kind":kind,"bytes":size,"sha256":h.hexdigest(),"status":status,"url":"https://datasets.tardis.dev"+path,"utc_download":datetime.datetime.now(datetime.timezone.utc).isoformat(),"decompressed_bytes":decompressed}
    except Exception as e:
        if part.exists():part.unlink()
        row={"day":day,"kind":kind,"status":"failed","reason":type(e).__name__,"http_code":getattr(e,"code",None)}
    with open("acquisition.jsonl","a") as f:f.write(json.dumps(row,sort_keys=True)+"\n")
    print(json.dumps(row,sort_keys=True),flush=True);time.sleep(1)
