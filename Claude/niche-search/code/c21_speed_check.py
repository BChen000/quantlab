import sys; sys.path.insert(0,'code'); import numpy as np, json; from multiprocessing import Pool; import c21_speed as S; E=S.E; R=S.R; F=S.F; n,m=S.n,S.m; r=S.r; SIC=S.SIC; Z=S.Z; P=np.load('/home/claude/work/dolt/p21.npy'); NO=R.NO; CD=np.array(R.day); mid=int(np.searchsorted(R.D,np.datetime64('2018-01-01')))
def sim(z):
    step,start,cash,N,cap,late,part=z; C=cash; H={}; T=0; cost=0; V=[]; lo0,end={0:(int(F[0]),n-1),1:(int(F[0]),mid),2:(mid,n-1)}[part]; i=lo0+start; stuck=0; days=0
    while i<end-late:
        k=i+late; a=int(np.searchsorted(F,k,side='right')-1); sp=np.nan_to_num(S.SP[a],nan=.01); p=P[i]; live=NO[k]==k
        if late:
            for j in H: H[j]*=1
        tot=C+sum(H.values())
        for j in [j for j in H if not(np.isfinite(p[j]) and p[j]>=.6)]:
            if not live[j]: stuck+=1; continue
            c=H[j]*sp[j]/2; C+=H[j]-c; cost+=c/tot; T+=1; del H[j]
        cnt={}
        for j in H: cnt[SIC[j]]=cnt.get(SIC[j],0)+1
        cand=np.where(np.isfinite(p)&(p>=.8)&live)[0]; tgt=tot/N
        for j in cand[np.argsort(-p[cand]-Z[i][cand]*1e-6,kind='stable')]:
            if len(H)>=N or C<tgt*.5: break
            if j in H or cnt.get(SIC[j],0)>=cap: continue
            q=float(R.PX[k,j]); s=int(min(tgt,C)//q) if np.isfinite(q) and q>0 else 0
            if s<1: continue
            c=s*q*sp[j]/2
            if s*q+c>C: continue
            H[j]=s*q; C-=s*q+c; cost+=c/tot; T+=1; cnt[SIC[j]]=cnt.get(SIC[j],0)+1
        e=min(i+step,end-late); days+=1
        for x in range(k+1,e+late+1):
            for j in H: H[j]*=1+float(r[x,j])
            V.append(C+sum(H.values()))
        i=e
    V=np.array(V); y=len(V)/252; return z,float((V[-1]/cash)**(1/y)-1),T/y,cost/y,float((V/np.maximum.accumulate(V)-1).min()),stuck/y
if __name__=='__main__':
    J=[(s,o,c,N,k,l,q) for c,N,k in ((1e4,40,4),(1e6,300,30)) for l,q in ((0,0),(1,0),(0,1),(0,2)) for s in (1,5,21,63) for o in range(0,63,7)]
    with Pool(2) as p: X=p.map(sim,J,chunksize=2)
    out={}
    for N in (40,300):
        for l,q,nm in ((0,0,'only real trading days'),(1,0,'bought and sold a day later'),(0,1,'2012-2017'),(0,2,'2018-2022')):
            g=[]
            for s in (1,5,21,63):
                v=np.array([x[1:] for x in X if x[0][0]==s and x[0][3]==N and x[0][5]==l and x[0][6]==q]); g.append((s,round(float(v[:,0].mean())*100,1),round(float(v[:,0].std(ddof=1))*100,1),round(float(v[:,1].mean())),round(float(v[:,2].mean())*100,2),round(float(v[:,3].min())*100)))
            out[f'{N} {nm}']=g; print(N,nm,'| (days, growth %, sd, trades/yr, cost %, worst fall %)',g,flush=True)
    json.dump(out,open('results/speed_check_strict.json','w'),indent=1)
