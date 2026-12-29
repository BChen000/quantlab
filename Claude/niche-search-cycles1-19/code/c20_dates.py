import subprocess,json,datetime as dt,os,time,gzip,threading
from concurrent.futures import ThreadPoolExecutor
UA=open('/home/claude/.secret/sec_ua').read().strip(); O='/home/claude/sec/er/'; LAST=dt.date(2022,12,31); lock=threading.Lock(); t0=[0.]
def g(u):
    for k in range(7):
        with lock:
            w=t0[0]+.14-time.time()
            if w>0: time.sleep(w)
            t0[0]=time.time()
        try: d=json.loads(subprocess.run(['curl','-s','-m','60','-A',UA,u],capture_output=True,text=True).stdout); d['hits']['total']['value']; return d
        except Exception: time.sleep(2*(k+1))
    raise RuntimeError(u)
def one(d):
    assert d<=LAST; f=O+f'{d}.json.gz'
    if os.path.exists(f): return 0
    R=[]; i=0
    while True:
        h=g(f'https://efts.sec.gov/LATEST/search-index?q=%222.02%22&forms=8-K&dateRange=custom&startdt={d}&enddt={d}&from={i}')['hits']
        for x in h['hits']:
            s=x['_source']
            if s['file_date']>str(LAST): continue
            R.append((s['adsh'],[int(c) for c in s['ciks']],s['file_date'],s.get('period_ending'),s.get('items'),s['form'],s.get('sics')))
        i+=100
        if i>=min(h['total']['value'],9900) or not h['hits']: break
    json.dump(R,gzip.open(f+'.tmp','wt')); os.replace(f+'.tmp',f); return len(R)
if __name__=='__main__':
    D=[dt.date(2011,3,1)+dt.timedelta(k) for k in range((LAST-dt.date(2011,3,1)).days+1)]; D=[d for d in D if d.weekday()<5]; t=time.time()
    with ThreadPoolExecutor(5) as p:
        for k,x in enumerate(p.map(one,D)):
            if k%300==0: print(D[k],x,round(time.time()-t),flush=True)
    print('done',len(os.listdir(O)))
