import sys, os; sys.path.insert(0,'code'); import numpy as np, warnings, datetime as dt, json; warnings.filterwarnings('ignore')
import c7_run as R
O='/home/claude/work/dolt/'; n,m=R.n,R.m; q=np.load(O+'sig13.npz'); F=q['F']; SIC=q['SIC']*(0 if os.environ.get('NOIND') else 1); C=O+'eng13%s.npz'%os.environ.get('TAG','')
def rk(x):
    o=np.argsort(np.argsort(x,kind='stable'),kind='stable').astype(np.float64); u,iv=np.unique(x,return_inverse=True); s=np.bincount(iv,o)/np.bincount(iv); return (s[iv]+.5)/len(x)*2-1
def ctrl(i,ok,K):
    g=SIC[ok]//100; u,c=np.unique(g,return_counts=True); big=set(u[(c>=15)&(u>0)].tolist()); g=np.where(np.isin(g,list(big)),g,-1); D=(g[:,None]==np.unique(g)[None,:]).astype(np.float64); return np.c_[D,*[rk(k[ok]) for k in K]]
if not os.path.exists(C):
    A=R.A; lo=R.LO.astype(int); idx=np.arange(n)[:,None]; f=np.take_along_axis(A,np.maximum(lo,0),0); f[(lo<0)|(idx-lo>10)]=np.nan; r=np.full((n,m),np.nan,np.float32); r[1:]=f[1:]/f[:-1]-1; sg=np.take_along_axis(R.SEG,np.maximum(lo,0),0); r[1:][sg[1:]!=sg[:-1]]=np.nan; r=np.clip(r,-1,1); del f,sg
    ended=np.zeros((n,m),bool); w=np.where(np.isfinite(R.PX),idx,-1).max(0)
    for j in range(m):
        if 0<=w[j]<n-6 and R.PX[w[j],j]<1: r[w[j]+1,j]=-.3
    i0=int(F[0])-5; EL=np.zeros((n,m),bool); X=np.full((n,m),np.nan,np.float32); CO={}; SP=np.full((len(F),m),np.nan,np.float32); H=None; b=R.cost['b']
    for i in range(i0,n):
        if (i-i0)%5==0 or H is None or i in set((F+1).tolist()):
            ok,lv,mo,px=R.univ(i); L=r[i-126:i]; mk=np.nanmean(np.where(ok,L,np.nan),1); c=np.isfinite(L); l0=np.where(c,L,0); cnt=c.sum(0); mm=mk[:,None]; sx=(c*mm).sum(0)/np.maximum(cnt,1); cov=(l0*mm).sum(0)/np.maximum(cnt,1)-l0.sum(0)/np.maximum(cnt,1)*sx; var=(c*mm**2).sum(0)/np.maximum(cnt,1)-sx**2; be=cov/np.where(var>0,var,np.nan); vo=np.nanstd(r[i-60:i],0); s=np.nansum(np.log1p(np.maximum(r[i-21:i],-.99)),0); K=[np.nan_to_num(k.astype(np.float64),nan=0.) for k in (lv,mo,s,vo,np.log(np.where(px>0,px,np.nan)),be)]; av=np.isfinite(px)&np.isfinite(lv); H=(ok,av,K)
        ok,av,K=H; use=ok&np.isfinite(r[i]); allv=(av|ok); M=ctrl(i,allv,K); pos=np.where(allv)[0]; fit=use[pos]; c,*_=np.linalg.lstsq(M[fit],r[i,pos[fit]].astype(np.float64),rcond=None); X[i,pos]=np.where(np.isfinite(r[i,pos]),r[i,pos]-M@c,np.nan); EL[i]=ok
    for a,i in enumerate(F):
        ok,lv,mo,px=R.univ(int(i)+1); vo=np.clip(np.nanstd(r[i-59:i+1],0),.005,.2); SP[a]=np.clip(np.exp(b[0]+b[1]*np.log(px)+b[2]*lv+b[3]*np.log(vo)),.001,.15); CO[a]=(ok,lv,mo,px)
    CC=[np.stack([CO[a][k] for a in range(len(F))]) for k in range(4)]; bb=np.zeros((len(F),m),np.float32); vv=np.zeros((len(F),m),np.float32); ss=np.zeros((len(F),m),np.float32)
    for a,i in enumerate(F):
        L=r[i-125:i+1]; mk=np.nanmean(np.where(CC[0][a],L,np.nan),1)[:,None]; c=np.isfinite(L); l0=np.where(c,L,0); k=np.maximum(c.sum(0),1); sx=(c*mk).sum(0)/k; bb[a]=np.nan_to_num(((l0*mk).sum(0)/k-l0.sum(0)/k*sx)/((c*mk**2).sum(0)/k-sx**2)); vv[a]=np.nan_to_num(np.nanstd(r[i-59:i+1],0)); ss[a]=np.nansum(np.log1p(np.maximum(r[i-20:i+1],-.99)),0)
    np.savez(C,X=X,r=r,SP=SP,OK=CC[0],LV=CC[1],MO=CC[2],PXF=CC[3],BE=bb,VO=vv,RV=ss); print('leftover daily volatility',round(float(np.nanstd(X[i0:][EL[i0:]])),4),'raw',round(float(np.nanstd(r[i0:][EL[i0:]])),4),'mean leftover of eligible',float(np.nanmean(X[i0:][EL[i0:]])))
E_=np.load(C); X=np.nan_to_num(E_['X']); r=np.nan_to_num(E_['r']); SP=E_['SP']; OK=E_['OK']; CT=[]
for a in range(len(F)):
    ok=OK[a]; CT.append((np.where(ok)[0],ctrl(0,ok,[np.nan_to_num(E_[k][a].astype(np.float64)) for k in ('LV','MO','RV','VO','BE')]+[np.nan_to_num(np.log(np.where(E_['PXF'][a]>0,E_['PXF'][a],1)).astype(np.float64))])))
Z=q['Z']; NEED=(1,2,3,4,5,6,7,8,11)
def score(ks,perm=None,need=3):
    out=[]
    for a in range(len(F)):
        pos,M=CT[a]; src=pos if perm is None else perm[pos]; S=np.zeros(len(pos)); c=np.zeros(len(pos)); cn=np.zeros(len(pos))
        for k in ks:
            z=Z[k,a,src]; g=np.isfinite(z)
            if g.sum()<50: continue
            S[g]+=rk(z[g]); c[g]+=1; cn[g]+=k in NEED
        g=(cn>=need) if need>1 else (c>=1)
        if g.sum()<200: out.append(None); continue
        s=S[g]/c[g]; b,*_=np.linalg.lstsq(M[g],s,rcond=None); e=s-M[g]@b; p=np.argsort(np.argsort(e))/len(e); out.append((pos[g],p))
    return out
def run(sc,top=.8,keep=.6,lag=0,mult=1.,side=1,det=False):
    w=np.zeros(m); G=np.zeros(n); N=np.zeros(n); T=[]; H=[]; con=np.zeros((len(F),m),np.float32) if det else None
    for a,i in enumerate(F):
        i=int(i)+lag
        if i>=n-1: break
        new=np.zeros(m)
        if sc[a] is not None:
            pos,p=sc[a]; p=p if side==1 else 1-p; held=w[pos]>0; s=(p>=top)|(held&(p>=keep)); new[pos[s]]=1/s.sum()
        d=np.abs(new-w); t=np.nansum(d*np.nan_to_num(SP[a],nan=.01))*mult/2; T.append(d.sum()/2); H.append((new>0).sum()); e=min(int(F[a+1])+lag,n-1) if a+1<len(F) else n-1; w=new
        for x in range(i+1,e+1):
            g=w*X[x]; G[x]=g.sum(); N[x]=G[x]-(t if x==i+1 else 0)
            if det: con[a]+=g
            w=w*(1+r[x]); y=w.sum(); w=w/y if y>0 else w
            if x==e and det: pass
    s=slice(int(F[0])+1+lag,n); return G[s],N[s],np.array(T),np.array(H),con
def nw(y,L=10):
    e=y-y.mean(); v=(e@e)/len(y)
    for l in range(1,L+1): v+=2*(1-l/(L+1))*(e[l:]@e[:-l])/len(y)
    return float(np.sqrt(v/len(y))*252)
_a=np.where(OK.any(0),OK.argmax(0),999); _b=np.where(OK.any(0),len(F)-1-OK[::-1].argmax(0),999); _ord=np.lexsort((OK.sum(0),_b//6,_a//6))
def fake(rng):
    p=np.arange(m); o=_ord; live=o[OK.any(0)[o]]; s=int(rng.integers(0,100)); cuts=[0]+list(range(s if s else 100,len(live),100))+[len(live)]
    for x,y in zip(cuts[:-1],cuts[1:]): g=live[x:y]; p[g]=rng.permutation(g)
    return p
