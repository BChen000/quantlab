import json, urllib.request, concurrent.futures as cf, time, io, csv
U=json.load(open('/home/claude/sec/sicnaics.json')); C=sorted({c for v in U.values() for c in v}); new={'211111':['211120','211130'],'211112':['211130'],'212111':['212114'],'212113':['212115'],'325192':['325194'],'325188':['325180'],'325181':['325180'],'325182':['325180'],'325131':['325130'],'325132':['325130'],'331111':['331110'],'322121':['322120'],'322122':['322120'],'331312':['331313'],'331311':['331313'],'334119':['334118'],'334113':['334118'],'333295':['333242'],'326211':['326211']}
def get(i):
    for t in range(4):
        try:
            r=urllib.request.urlopen(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={i}&cosd=2001-01-01&coed=2022-12-31',timeout=40).read().decode()
            if not r.startswith('observation'): return i,None
            return i,[(a[0],float(a[1])) for a in csv.reader(io.StringIO(r)) if a[0][:2]=='20' and a[1] not in('','.')]
        except urllib.error.HTTPError as e:
            if e.code==404: return i,None
            time.sleep(2*(t+1))
        except Exception: time.sleep(2*(t+1))
    return i,None
I=sorted({f'PCU{x}{x}' for c in C for x in [c]+new.get(c,[])}); O={}
with cf.ThreadPoolExecutor(5) as p:
    for i,r in p.map(get,I):
        if r and r[0][0]<'2010-06-01' and r[-1][0]>='2013-01-01': O[i]=r
for i in ('WPU017107','WPU01','WPU0122'): O[i]=get(i)[1]
json.dump(O,open('/home/claude/sec/ppi.json','w')); print('asked',len(I),'got',len(O)); W={}
for s,v in U.items():
    k=[f'PCU{x}{x}' for c in v for x in [c]+new.get(c,[]) if f'PCU{x}{x}' in O]
    if k: W[s]=sorted(set(k))
W['0200']=['WPU017107']; W['0100']=['WPU01']; json.dump(W,open('/home/claude/sec/sicppi.json','w')); print('industries with a price',len(W)); assert max(r[-1][0] for r in O.values())<='2022-12-31'
