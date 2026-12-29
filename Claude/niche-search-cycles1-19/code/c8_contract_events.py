import sys; sys.path.insert(0,'code'); import json, glob, gzip, re, numpy as np, polars as pl, datetime as dt, pickle, collections
DROP={'INC','INCORPORATED','CORP','CORPORATION','CO','COMPANY','LTD','LIMITED','LLC','LP','LLP','PLC','THE','NV','SA','AG','DE','MD','NY','NJ','PA','VA','NEW','OH','CA','TX','MA','FL','WI','MN','GA','NC','DEL','ET','AL'}
def norm(s):
    s=re.sub(r'/[A-Z ]{2,5}/?$','',s.upper()); s=re.sub(r"[.']",'',s); w=re.sub(r'[^A-Z0-9& ]',' ',s).replace('&',' AND ').split()
    while w and w[0]=='THE': w=w[1:]
    while len(w)>1 and w[-1] in {'INC','INCORPORATED','CORP','CORPORATION','CO','COMPANY','LTD','LIMITED','LLC','LP','LLP','PLC'}: w=w[:-1]
    return ' '.join(w)
N=collections.defaultdict(set)
for f in sorted(glob.glob('/home/claude/sec/idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.split('|')
        if len(p)==5 and p[2] in('10-K','10-Q'): N[norm(p[1])].add(int(p[0]))
one={k:next(iter(v)) for k,v in N.items() if len(v)==1 and len(k)>=4}; Q={}
for f in sorted(glob.glob('/home/claude/sec/usa/*.json')):
    y,q=int(f[-10:-6]),int(f[-6]); A=collections.Counter()
    for nm,a,u in json.load(open(f)):
        c=one.get(norm(nm or ''))
        if c: A[c]+=a or 0
    Q[y*4+q-1]=A
fin=pl.read_parquet('/home/claude/sec/fin.parquet').filter(pl.col('assets')>0).select('cik','filed','assets').sort('cik','filed'); G={}
for c,d,a in fin.iter_rows(): G.setdefault(c,[]).append((d,a))
E=[]; miss=0
for q in sorted(Q):
    if any(q-a not in Q for a in range(1,5)): continue
    y,n=divmod(q,4); e=dt.date(y+(n==3),(3*n+3)%12+1,1)-dt.timedelta(1); d=e+dt.timedelta(100)
    for c,a in Q[q].items():
        L=[x for x in G.get(c,[]) if x[0]<=d]
        if not L or (d-L[-1][0]).days>400: miss+=1; continue
        if a-np.mean([Q[q-k].get(c,0) for k in range(1,5)])>=.05*L[-1][1]: E.append((c,d))
print('quarters',len(Q),'company names',len(one),'matched companies',len({c for A in Q.values() for c in A}),'no recent assets',miss,'events',len(E),'by year',sorted(collections.Counter(d.year for _,d in E).items()))
p='/home/claude/sec/events8.pkl'; X=pickle.load(open(p,'rb')); X[43]=E; pickle.dump(X,open(p,'wb')); inv={}
for k,c in one.items(): inv.setdefault(c,k)
print([(inv[c],str(d)) for c,d in E[::max(1,len(E)//15)]])
