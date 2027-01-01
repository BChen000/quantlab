import sys; sys.path.insert(0,'work/ind/code'); import os; os.chdir('work/ind')
import numpy as np, datetime as dt, json, collections, c7_run as R
W='work/d31/'; D=R.D; n=R.n; d13=collections.defaultdict(list); am=collections.defaultdict(set)
for l in open(W+'forms.tsv'):
    f,nm,c,d,p=l.rstrip('\n').split('\t')
    if f=='SC 13D': d13[c].append(d)
    if f=='SC 13D/A' and '2012-07-01'<=d<='2022-12-20': am[c].add((d,p))
out=[]
for c,S in am.items():
    if c not in d13: continue
    G=[dt.date.fromisoformat(q) for q in d13[c]]
    for d,p in sorted(S):
        x=dt.date.fromisoformat(d)
        if not any(10<=(x-g).days<=120 for g in G): continue
        i=int(np.searchsorted(D,np.datetime64(d)))
        if i<200 or i>=n-2: continue
        j=R.tick(int(c),x)
        if j is None or not R.univ(i)[0][j]: continue
        out.append((c,d,p,i,int(j)))
print(len(out),len({o[0] for o in out})); json.dump(out,open(W+'am.json','w'))
