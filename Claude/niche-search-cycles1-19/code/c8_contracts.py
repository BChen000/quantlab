import json, urllib.request, datetime as dt, os, time, concurrent.futures as cf
O='/home/claude/sec/usa/'; os.makedirs(O,exist_ok=True); U='https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/'
Q=[(y,q) for y in range(2011,2023) for q in range(1,5) if (y,q)>=(2011,3) and (y,q)<=(2022,2)]
def one(a):
    y,q=a; f=O+f'{y}{q}.json'
    if os.path.exists(f): return a,0
    s=dt.date(y,3*q-2,1); e=dt.date(y+(q==4),(3*q)%12+1,1)-dt.timedelta(1); R=[]
    for p in range(1,51):
        b=json.dumps({"filters":{"time_period":[{"start_date":str(s),"end_date":str(e)}],"award_type_codes":["A","B","C","D"]},"limit":100,"page":p}).encode()
        for t in range(6):
            try: d=json.load(urllib.request.urlopen(urllib.request.Request(U,b,{'Content-Type':'application/json'}),timeout=90)); break
            except Exception as x: err=x; time.sleep(4*(t+1))
        else: print('fail',a,p,err,flush=True); return a,-1
        R+=[(r['name'],r['amount'],r['uei']) for r in d['results']]
        if not d['page_metadata']['hasNext']: break
        time.sleep(.15)
    json.dump(R,open(f,'w')); print(a,len(R),R[-1][1],flush=True); return a,len(R)
with cf.ThreadPoolExecutor(6) as x: list(x.map(one,Q))
print('DONE')
