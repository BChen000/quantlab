import sys; sys.path.insert(0,'work/ind/code'); import os; os.chdir('work/ind')
import numpy as np, datetime as dt, json, collections, c7_run as R
W='work/d31/'; D=R.D; n=R.n
L=[l.rstrip('\n').split('\t') for l in open(W+'forms.tsv')]
def spot(c,d):
    i=int(np.searchsorted(D,np.datetime64(d)))
    if i<200 or i>=n-2: return None
    j=R.tick(int(c),dt.date.fromisoformat(d))
    if j is None: return None
    return i,j,bool(R.univ(i)[0][j])
cnt=collections.Counter(); rw=[]; act=[]
for f,nm,c,d,p in L:
    if f=='RW' and '2012-07-01'<=d<='2022-12-20':
        cnt['RW']+=1; s=spot(c,d)
        if s is None: continue
        cnt['RW listed']+=1
        if s[2]: cnt['RW in universe']+=1; rw.append((nm,c,d,p,int(s[0]),int(s[1])))
d13=collections.defaultdict(set); dfa=collections.defaultdict(set)
for f,nm,c,d,p in L:
    if f=='SC 13D': d13[c].add(d)
    if f=='DFAN14A': dfa[c].add((d,p))
for c,S in dfa.items():
    last=None
    for d,p in sorted(S):
        cnt['DFAN14A']+=1; x=dt.date.fromisoformat(d); first=last is None or (x-last).days>365; last=x
        if not first or not '2012-07-01'<=d<='2022-12-20': continue
        cnt['first DFAN14A in a year']+=1; s=spot(c,d)
        if s is None: continue
        cnt['.. listed']+=1
        if not s[2]: continue
        cnt['.. in universe']+=1
        g=[(x-dt.date.fromisoformat(q)).days for q in d13.get(c,())]; ok=any(10<=k<=120 for k in g); cnt['.. with a 13D 10-120 days before']+=ok
        act.append((c,d,p,int(s[0]),int(s[1]),ok,sorted(k for k in g if k>=0)[:5]))
print(cnt); json.dump(dict(rw=rw,act=act),open(W+'cand.json','w'))
