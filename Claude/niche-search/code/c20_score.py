import sys, os; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json; from multiprocessing import Pool; from statistics import NormalDist as ND
f=ND().cdf; TAG=os.environ.get('TAG',''); Z=np.load(E.O+'sig20.npz')['Z']; GP=np.load(E.O+'sig16.npz')['Z'][4]; nF=len(E.F); day=np.array(E.R.day); YY=np.array([d.year for d in day[int(E.F[0])+1:]]); MIN=int(os.environ.get('MINN','200'))
def score(k,perm=None,shift=0):
    out=[]
    for a in range(nF):
        pos,M=E.CT[a]; src=pos if perm is None else perm[pos]; b=(a+shift)%nF
        if k==74: u,v=GP[b,src],Z[1,b,src]; g=np.isfinite(u)&np.isfinite(v)
        else: u=Z[k-71,b,src]; g=np.isfinite(u)
        if g.sum()<MIN: out.append(None); continue
        s=E.rk(u[g]) if k!=74 else (E.rk(u[g])+E.rk(v[g]))/2; X=M[g]; X=X[:,X.std(0)>0] if TAG else X
        if TAG: X=np.c_[np.ones(len(X)),X]
        c,*_=np.linalg.lstsq(X,s,rcond=None); e=s-X@c; out.append((pos[g],np.argsort(np.argsort(e,kind='stable'))/len(e)))
    return out
def fk(z):
    k,kind,s=z; q=score(k,E.fake(np.random.default_rng(20000+s))) if kind=='p' else score(k,shift=s); G,N,*_=E.run(q); W,*_=E.run(q,side=-1); return G.mean()*252,W.mean()*252
if __name__=='__main__':
    main=[71,73] if TAG else [72,74]; out={}
    with Pool(2) as p:
        for k in main+[x for x in (71,72,73,74) if x not in main]:
            q=score(k); G,N,T,H,_=E.run(q); W,*_=E.run(q,side=-1); K=np.array(p.map(fk,[(k,'p',s) for s in range(150)],chunksize=5)) if k in main else np.zeros((2,2)); sh=list(range(6,nF-5)); Q=np.array(p.map(fk,[(k,'s',s) for s in sh],chunksize=5)) if k in main else np.zeros((2,2)); se=E.nw(N); a,b=K[:,0].std(ddof=1),Q[:,0].std(ddof=1); sd=max(se,a,b)
            print('\n==',k,'(main)' if k in main else '(other setting, not counted)','| months held',sum(x is not None for x in q),'of',nF,'stocks held',round(float(H[H>0].mean()),0),'| noise: own',round(se,4),'shuffles',round(a,4),'shifts',round(b,4),'| smallest edge seen 80% of the time, loose',round(2.4866*sd,4),'strict',round((3.17+.8416)*sd,4),flush=True)
            y=N.mean()*252; mean=max(K[:,0].mean(),Q[:,0].mean(),0); D=G-W; o=dict(held=float(H[H>0].mean()),turn=float(T.mean()),cost=float((G-N).mean()*252),top_gross=float(G.mean()*252),top_net=float(y),p=float(max(1-f(y/se),1-f((y-0)/sd))),fake_mean=float(mean),halves=[float(N[YY<=2017].mean()*252),float(N[YY>=2018].mean()*252)],bottom_gross=float(W.mean()*252),gap=float(D.mean()*252),gap_z=float(D.mean()*252/max(E.nw(D),(K[:,0]-K[:,1]).std(ddof=1),(Q[:,0]-Q[:,1]).std(ddof=1))),gap_halves=[float(D[YY<=2017].mean()*252),float(D[YY>=2018].mean()*252)],late1=float(E.run(q,lag=1)[1].mean()*252),late5=float(E.run(q,lag=5)[1].mean()*252),double_cost=float((2*N-G).mean()*252)); lv=E.E_['LV']
            for nm,lo,hi in (('under_1M',0,1e6),('1M_to_5M',1e6,5e6),('over_5M',5e6,1e12)): x=E.run([None if s is None else (s[0],np.where((np.exp(lv[a][s[0]])>=lo)&(np.exp(lv[a][s[0]])<hi),s[1],0)) for a,s in enumerate(q)])[1]; o['net_'+nm]=float(x.mean()*252)
            o={a:([round(z,4) for z in b] if isinstance(b,list) else round(b,4)) for a,b in o.items()}; out[k]=o; print('  ',o,flush=True)
    json.dump(out,open(f'results/cycle20{TAG}.json','w'),indent=1)
