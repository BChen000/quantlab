import numpy as np, polars as pl, pickle, datetime as dt, json, sys, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'/home/claude/work/ind/code')
from c7_events import clusters
O='/home/claude/work/dolt/'; S='/home/claude/sec/'; NAME='panel12up.npz' if 'up' in sys.argv else 'panel12.npz'
z=np.load(O+NAME); A,PX,DV,LO,NO,SEG,LIVE,OpA,Hi,Lo,C,DO=(z[k] for k in ('A','PX','DV','LO','NO','SEG','LIVE','OpA','Hi','Lo','C','D')); day,keys,cu=pickle.load(open(O+'grid7.pkl','rb')); n,m=A.shape; D=np.array(day,dtype='datetime64[D]'); kj={k:j for j,k in enumerate(keys)}; J=np.arange(m)
LS=np.maximum.accumulate(np.where(LIVE,np.arange(n)[:,None],-1),0).astype(np.int16)
sm=pl.read_parquet(S+'symmap.parquet').sort('cik','d'); SY={}
for c,k,d,_ in sm.iter_rows(): SY.setdefault(c,[]).append((d,k))
def tick(c,d):
    L=SY.get(c)
    if not L: return None
    i=min(int(np.searchsorted(D,np.datetime64(d))),n-1); T=[(abs((x-d).days),k) for x,k in L if abs((x-d).days)<=400]; best={}
    for a,k in T: best[k]=min(a,best.get(k,999))
    for k,_ in sorted(best.items(),key=lambda x:x[1]):
        j=kj.get(k)
        if j is not None and i-LS[i,j]<=5: return j
    return None
FC=None
def ftd():
    global FC
    if FC is None:
        need=set(cu); f=pl.read_parquet(S+'ftd.parquet',columns=['d','cusip','p']).sort('cusip','d'); e=f['cusip'].to_numpy(); u,b=np.unique(e,return_index=True); b=np.append(b,len(e)); FC=(dict(zip(u.tolist(),zip(b[:-1].tolist(),b[1:].tolist()))),np.searchsorted(D,f['d'].to_numpy().astype('datetime64[D]'))-1,f['p'].to_numpy())
    return FC
import os
VL,VH=[float(x) for x in os.environ.get('VLIM','2e5,2e7').split(',')]
cache={}
def univ(i):
    if i not in cache:
        b=i-1; h=DV[i-60:i]; v=np.nanmedian(h,axis=0); a=LO[b].astype(int); a0=LO[i-127].astype(int); ok=(a>=0)&(b-a<=5)&(a0>=0)&(i-127-a0<=5)&(b-LS[b]<=5); c=np.where(ok,PX[np.maximum(a,0),J],np.nan); p1=np.where(ok,A[np.maximum(a,0),J],np.nan); p0=np.where(ok,A[np.maximum(a0,0),J],np.nan); mo=p1/p0-1; same=SEG[np.maximum(a,0),J]==SEG[np.maximum(a0,0),J]
        e=NO[i].astype(int); ent=(e<n)&(e-i<=5); ent&=SEG[np.minimum(e,n-1),J]==SEG[np.maximum(a,0),J]
        ok&=(c>=2)&(v>=VL)&(v<=VH)&(np.isfinite(h).sum(0)>=50)&np.isfinite(mo)&(mo<10)&same&ent; cache[i]=(ok,np.log(np.where(v>0,v,np.nan)).astype(np.float32),mo.astype(np.float32),c.astype(np.float32))
        if len(cache)>400: cache.pop(next(iter(cache)))
    return cache[i]
TAG=dict(normal=0,stale=0,followed=0,ended=0,ended_under_1=0)
def one(i,h,j,op=False,tag=False):
    e0=int(NO[i,j])
    if e0>=n or e0-i>5: return np.nan
    s=SEG[e0,j]; e=min(i+h,n-1); p0=A[e0,j]
    if op: 
        if not np.isfinite(OpA[i,j]) or not np.isfinite(A[i,j]) or abs(np.log(max(OpA[i,j],1e-9)/A[i,j]))>np.log(1.5): return np.nan
        p0=OpA[i,j]
    l=int(LO[e,j])
    while l>e0 and SEG[l,j]!=s: l=int(LO[l-1,j])
    if l<e0: return np.nan
    r=A[l,j]/p0-1
    if e-l<=5: k='normal'
    elif e-LS[e,j]<=5 and SEG[min(int(NO[e,j]),n-1),j]==s: k='stale'
    else:
        k='ended'; q=np.where(C[max(0,l-130):l+2,j]>0)[0]
        if len(q):
            id_=cu[C[max(0,l-130)+q[-1],j]-1]; u,dd,pp=ftd(); w=u.get(id_)
            if w: x=dd[w[0]:w[1]]; y=np.where((x>l+1)&(x<=e))[0]; 
            if w and len(y):
                f=np.round(pp[w[0]+np.where(x>l+1)[0][:12]],4); c_=np.unique(f,return_counts=True)[1]
                if len(c_)<=2 or (len(f)>=6 and c_.max()>=.7*len(f)): y=y[:0]
            if w and len(y):
                t=pp[w[0]+y[-1]]/PX[l,j]
                if t<4: r=(1+r)*t-1; k='followed'
        if k=='ended' and PX[l,j]<1: r=(1+r)*.7-1; k='ended_under_1'
    if tag: TAG[k]+=1
    return r
cost=json.load(open('/home/claude/work/ind/results/cycle7_spread_model.json')) if __import__('os').path.exists('/home/claude/work/ind/results/cycle7_spread_model.json') else None
def vol(i,j):
    a=A[max(0,i-60):i,j]; a=a[np.isfinite(a)]; return float(np.clip(np.std(np.diff(np.log(a))),.005,.2)) if len(a)>=15 else .03
def spread(i,j,q='b'):
    o,lv,mo,c=univ(i); b=cost[q]; return float(np.clip(np.exp(b[0]+b[1]*np.log(c[j])+b[2]*lv[j]+b[3]*np.log(vol(i,j))),.001,.15))
def place(ev,gap=180):
    L=[];la={};c=dict(raw=0,no_listed_ticker=0)
    for q,d in sorted(ev,key=lambda x:x[1]):
        if d<dt.date(2011,12,1): continue
        c['raw']+=1
        if q in la and (d-la[q]).days<gap: continue
        la[q]=d; j=tick(q,d)
        if j is None: c['no_listed_ticker']+=1; continue
        L.append((j,int(np.searchsorted(D,np.datetime64(d),side='right')),q,d))
    return L,c
def evaluate(L,c=None,h=63,delays=(1,2,3,5,10),lo=None,hi=dt.date(2022,9,30),K=20):
    lo=lo or dt.date(2012,7,1); c=dict(c or {},outside_window=0,outside_limits=0,used=0); ban=np.zeros((n,m),bool)
    for j,i,*_ in L: ban[i:min(n,i+126),j]=True
    R=[];X=[]
    for j,i,q,d in sorted(L,key=lambda x:x[1]):
        if i>=n or day[i]<lo or day[i]>hi or i+h>=n: c['outside_window']+=1; continue
        ok,lv,mo,px=univ(i)
        if not ok[j]: c['outside_limits']+=1; continue
        s=ok&~ban[i]; s[j]=False; w=np.where(s)[0]
        if len(w)<50: c['outside_limits']+=1; continue
        e=((lv[w]-lv[j])/np.nanstd(lv[w]))**2+((mo[w]-mo[j])/np.std(mo[w]))**2; k=w[np.argpartition(e,K)[:K+1]]; k=k[np.argsort(e[np.searchsorted(w,k)])]
        r=np.array([one(i,h,int(a),tag=(a==j)) for a in [j,*k]]); 
        if not np.isfinite(r[0]) or np.isfinite(r[1:]).sum()<15: c['outside_limits']+=1; continue
        r[1:]=np.where(np.isfinite(r[1:]),r[1:],np.nanmean(r[1:])); rec=dict(t=keys[j],j=int(j),i=int(i),cik=q,filed=d,day=day[i],r=float(r[0]),bench=float(r[1:K+1].mean()),gap=float(r[0]-r[1:K+1].mean()),cost=spread(i,j) if cost else np.nan,cost75=spread(i,j,'b75') if cost else np.nan,dv=float(np.exp(lv[j])),px=float(px[j]),dolt=bool(DO[i-3:i+1,j].any()),bench_ended=0)
        for y in delays:
            if i+y+h<n: a=np.array([one(i+y,h,int(b)) for b in [j,*k[:K]]]); rec[f'd{y}']=float(a[0]-np.nanmean(a[1:])) if np.isfinite(a[0]) else np.nan
            else: rec[f'd{y}']=np.nan
        a=np.array([one(i,h,int(b),op=True) for b in [j,*k[:K]]]) if delays else np.array([np.nan]); rec['open']=float(a[0]-np.nanmean(a[1:])) if np.isfinite(a[0]) and np.isfinite(a[1:]).sum()>=8 else np.nan
        R.append(rec); X.append(r[1:]); c['used']+=1
    return c,R,np.array(X)
def blocks(R,I):
    g={}
    for a in I: g.setdefault((R[a]['day'].year,R[a]['day'].month),[]).append(a)
    B=[];h=[]
    for k in sorted(g):
        h+=g[k]
        if len(h)>=3: B.append(np.array(h)); h=[]
    return B
def stats(R,X,f=lambda r:True,seed=7,net=True):
    I=[a for a,r in enumerate(R) if f(r)]
    if len(I)<30: return dict(n=len(I))
    B=blocks(R,I); mean=lambda v:np.array([np.nanmean(v[b]) for b in B]); g=np.array([r['gap'] for r in R]); c=np.array([r['cost'] for r in R]); c=np.where(np.isfinite(c),c,.01); T=mean(g).mean(); N=mean(g-c).mean(); rng=np.random.default_rng(seed); K=X.shape[1]; S0=X.sum(1); nu=np.array([mean((lambda p:p-(S0-p)/(K-1))(X[np.arange(len(X)),rng.integers(0,K,len(X))])).mean() for _ in range(2000)]); s=np.sort(g[I])[::-1]; sn=np.sort((g-c)[I])[::-1]; cut=lambda q:round(float(sn[int(np.ceil(len(I)*q)):].mean()),4)
    o=dict(n=len(I),months=len(B),gap=round(float(T),4),p_gross=round(float((1+(nu>=T).sum())/2001),4),cost=round(float(c[I].mean()),4),net=round(float(N),4),p_net=round(float((1+(nu>=N).sum())/2001),4),per_trade_net=round(float(sn.mean()),4),median_net=round(float(np.median(sn)),4),win_rate=round(float((sn>0).mean()),3),net_without_best1=cut(.01),net_without_best2=cut(.02),net_without_best5=cut(.05))
    if 'cost75' in R[0]: c7=np.array([r['cost75'] for r in R]); o['net_cost75']=round(float(mean(g-np.where(np.isfinite(c7),c7,.01)).mean()),4)
    for y in ('open','d1','d2','d3','d5','d10'):
        v=np.array([r.get(y,np.nan) for r in R])[I]
        if np.isfinite(v).sum()>=30: o[y]=round(float(np.nanmean(v)),4); o[y+'_n']=int(np.isfinite(v).sum())
    o['per_trade_gross']=round(float(g[I].mean()),4); return o
