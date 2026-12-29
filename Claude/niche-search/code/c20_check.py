import sys; sys.path.insert(0,'code'); import numpy as np, json, gzip, glob, datetime as dt, c7_run as R
X=np.load(R.O+'eng13.npz')['X']; D=R.D; rng=np.random.default_rng(5); fs=sorted(glob.glob('/home/claude/sec/er/*.json.gz')); fs=[f for f in fs if f[-18:-8]>='2012-08-01']; S={k:[] for k in range(-5,6)}; calm=[]
for f in fs:
    for ad,cs,d,pe,it,fm,_ in json.load(gzip.open(f,'rt')):
        if fm!='8-K' or '2.02' not in (it or []): continue
        if 16160 in cs: calm.append(d)
        if rng.random()>.15: continue
        j=R.tick(cs[0],dt.date.fromisoformat(d)); i=int(np.searchsorted(D,np.datetime64(d)))
        if j is None or i-5<0 or i+5>=R.n: continue
        for k in S: S[k].append(X[i+k,j])
o={k:round(float(np.nanmean(np.abs(v)))*100,2) for k,v in S.items()}; print('average size of move, % by day from release',o,'n',len(S[0])); print('Cal-Maine dates',calm[-16:]); json.dump(dict(move_by_day=o,n=len(S[0]),calm=calm),open('results/cycle20_dates_check.json','w'),indent=1)
