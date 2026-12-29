import sys, json, polars as pl, datetime as dt, collections; sys.path.insert(0,'code')
from c7_events import clusters
x=pl.read_parquet('/home/claude/sec/buys.parquet'); B=clusters(x); x=x.with_columns(pl.col('own').cast(pl.Int64,strict=False).cast(pl.String)); E=clusters(x); print('events with unpadded ids',len(B),'corrected',len(E),'only before',len(set(B)-set(E)),'only after',len(set(E)-set(B))); ct=json.load(open('/tmp/ct.json')); r=ct['data'] if 'data' in ct else list(ct.values()); cur={int(a[0] if isinstance(a,list) else a['cik_str']) for a in r}
L=[e for e in E if e[0] in cur]; print('whole market',len(E),'still listed',len(L)); cut=dt.date(2022,11,29); ep=dt.date(1970,1,1)
F=[tuple(map(int,q.replace(',',' ').split()[:2])) for q in open('data/insider_I1.txt') if q.strip() and q[0].isdigit()] if ',' in open('data/insider_I1.txt').readline() else None
print(open('data/insider_I1.txt').readline()[:200]); print('filed after 2022-11-29:',sum(d>cut for _,d in L),'| up to that day:',sum(d<=cut for _,d in L)); print('by year',sorted(collections.Counter(d.year for _,d in E).items()))
tk=collections.defaultdict(set)
for a in r: c=int(a[0] if isinstance(a,list) else a['cik_str']); t=str(a[2] if isinstance(a,list) else a['ticker']).upper(); tk[t].add(c)
T=collections.defaultdict(set)
for l in open('data/insider_I1.txt'):
    p=l.split(); T[p[0]]|={ep+dt.timedelta(int(q)) for q in p[1:]}
old={(c,d) for t,s in T.items() for c in tk[t.upper()] for d in s}; new={e for e in L if e[1]<=cut}; print('supplied',sum(len(s) for s in T.values()),'matched to companies',len(old)); print('supplied only',sorted(old-new)[:20],'recount only',sorted(new-old)[:20])
for c in {e[0] for e in (old^new)}: print(c,[t for t,s in tk.items() if c in s],x.filter(pl.col('cik')==c).sort('fd').select('acc','fd','td','s','p','own').tail(12) if len(old^new)<6 else '')
