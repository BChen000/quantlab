import os; os.environ['NOIND']='1'; os.environ['TAG']='_noind'
import sys; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json, datetime as dt; from multiprocessing import Pool; from statistics import NormalDist as ND
R=E.R; day=np.array(R.day); m=E.m; SIC=np.load(E.O+'sig13.npz')['SIC']; W=json.load(open('/home/claude/sec/sicppi.json')); P={k:{(int(a[:4]),int(a[5:7])):v for a,v in r} for k,r in json.load(open('/home/claude/sec/ppi.json')).items()}; IND=sorted(W); ii={int(s):k for k,s in enumerate(IND)}; J=np.array([ii.get(int(s),-1) for s in SIC])
def back(y,mo,k): q=y*12+mo-1-k; return q//12,q%12+1
def push(s,y,mo):
    v=[]
    for i in W[s]:
        a=[P[i].get(back(y,mo,k)) for k in (0,3,12,15)]
        if all(a): v.append(np.log(a[0]/a[1])-np.log(a[2]/a[3]))
    return np.mean(v) if v else np.nan
def table(lag):
    Z=np.full((len(E.F),len(IND)),np.nan)
    for a,i in enumerate(E.F):
        d=day[int(i)]; eom=int(i)+1<len(day) and day[int(i)+1].month!=d.month; y,mo=back(d.year,d.month,lag+(0 if eom else 1)); Z[a]=[push(s,y,mo) for s in IND]
    return Z
def sc(Z,perm=None):
    out=[]
    for a in range(len(E.F)):
        pos,M=E.CT[a]; j=J[pos]; z=np.where(j>=0,(Z[a] if perm is None else Z[a][perm])[np.maximum(j,0)],np.nan); g=np.isfinite(z)
        if g.sum()<100: out.append(None); continue
        s=E.rk(z[g]); b,*_=np.linalg.lstsq(M[g],s,rcond=None); e=s-M[g]@b; out.append((pos[g],np.argsort(np.argsort(e))/len(e)))
    return out
def base(S):
    G,*_=E.run([None if s is None else (s[0],np.ones(len(s[0]))) for s in S],top=.5,keep=.5); return G
Z=table(1); real=sc(Z); B=base(real); live=np.isfinite(Z).any(0)
def fk(s): rng=np.random.default_rng(700+s); p=np.arange(len(IND)); k=np.where(live)[0]; p[k]=rng.permutation(k); G,N,*_=E.run(sc(Z,p)); return (G-B).mean()*252
if __name__=='__main__':
    with Pool(2) as p: K=np.array(p.map(fk,range(200),chunksize=10))
    G,N,T,H,_=E.run(real); g=G-B; n=N-B; se=E.nw(n); sd=K.std(ddof=1); y=n.mean()*252; f=ND().cdf; Y=np.array([d.year for d in day[int(E.F[0])+1:]]); w,*_=E.run(real,side=-1)
    o=dict(industries=int(live.sum()),companies=float(np.mean([len(s[0]) for s in real if s])),held=H.mean(),gross=g.mean()*252,net=y,noise_nw=se,noise_fake=sd,fake_mean=K.mean(),p=max(1-f(y/se),1-f((y-max(K.mean(),0))/sd)),net_2012_2017=n[Y<=2017].mean()*252,net_2018_2022=n[Y>=2018].mean()*252,bottom_fifth_gross=(w-B).mean()*252,turnover=T.mean(),smallest_edge_80pct=(1.645+.8416)*max(se,sd))
    for nm,l in (('one_month_faster_not_public',0),('one_month_slower',2)): x,xn,*_=E.run(sc(table(l))); o[nm]=(xn-B).mean()*252
    ls=G-w; o['top_minus_bottom']=ls.mean()*252; o['top_minus_bottom_z']=ls.mean()*252/E.nw(ls); o={k:round(float(v),4) for k,v in o.items()}; json.dump(o,open('results/cycle15_pool.json','w'),indent=1); [print(k,v) for k,v in o.items()]
