import sys, os; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json; R=E.R; n,m=E.n,E.m; tag=os.environ.get('TAG','') or 'main'; day=np.array(R.day)
A=R.A; lo=R.LO.astype(int); idx=np.arange(n)[:,None]; f=np.take_along_axis(A,np.maximum(lo,0),0); f[(lo<0)|(idx-lo>10)]=np.nan; u=np.full((n,m),np.nan,np.float32); u[1:]=f[1:]/f[:-1]-1; sg=np.take_along_axis(R.SEG,np.maximum(lo,0),0); u[1:][sg[1:]!=sg[:-1]]=np.nan; u=np.nan_to_num(np.clip(u,-1,20)); ex=np.where(u>1,u-1,0); del f,sg
sc=E.score(range(1,12)); i0=int(E.F[0])+1; Y=np.array([d.year for d in day[i0:]]); out={}
def raw(side):
    w=np.zeros(m); P=np.zeros(n); X=np.zeros(n)
    for a,i in enumerate(E.F):
        i=int(i); pos,p=sc[a] if sc[a] is not None else (np.array([],int),np.array([])); p=p if side==1 else 1-p; held=w[pos]>0; s=(p>=.8)|(held&(p>=.6)); new=np.zeros(m); new[pos[s]]=1/max(s.sum(),1); t=(np.abs(new-w)*np.nan_to_num(E.SP[a],nan=.01)).sum()/2; e=int(E.F[a+1]) if a+1<len(E.F) else n-1; w=new
        for x in range(i+1,e+1): P[x]=(w*E.r[x]).sum()-(t if x==i+1 else 0); X[x]=(w*ex[x]).sum(); w=w*(1+E.r[x]); y=w.sum(); w=w/y if y>0 else w
    return P[i0:],X[i0:]
S={}
for nm,side in (('best fifth',1),('worst fifth',-1)):
    G,N,T,H,_=E.run(sc,side=side); P,X=raw(side); S[nm]=G; se=E.nw(G); out[nm]=dict(gross=G.mean()*252,z=G.mean()*252/se,first_half=G[Y<=2017].mean()*252,second_half=G[Y>=2018].mean()*252,cost=(G-N).mean()*252,added_back_by_removing_cap=X.mean()*252,gross_uncapped=(G+X).mean()*252,z_uncapped=(G+X).mean()*252/E.nw(G+X),held=H.mean(),actual_growth_year=float(np.prod(1+P)**(252/len(P))-1),worst_fall=float((np.cumprod(1+P)/np.maximum.accumulate(np.cumprod(1+P))-1).min()))
D=S['best fifth']-S['worst fifth']; out['best minus worst']=dict(gross=D.mean()*252,z=D.mean()*252/E.nw(D),first_half=D[Y<=2017].mean()*252,second_half=D[Y>=2018].mean()*252,years_positive=sum(D[Y==y].mean()>0 for y in np.unique(Y)),years=len(np.unique(Y)))
b=np.zeros(n)
for a,i in enumerate(E.F):
    e=int(E.F[a+1]) if a+1<len(E.F) else n-1; w=E.OK[a].astype(float); w/=w.sum()
    for x in range(int(i)+1,e+1): b[x]=(w*E.r[x]).sum(); w=w*(1+E.r[x]); w/=w.sum()
b=b[i0:]; out['all eligible stocks']=dict(actual_growth_year=float(np.prod(1+b)**(252/len(b))-1),worst_fall=float((np.cumprod(1+b)/np.maximum.accumulate(np.cumprod(1+b))-1).min()))
if tag=='main':
    rng=np.random.default_rng(2); res={}
    for k in (20,50,100):
        v=[]
        for t in range(60):
            s2=[None if s is None else (s[0][(s[1]>=.8)][q:=rng.permutation((s[1]>=.8).sum())[:k]],np.ones(min(k,(s[1]>=.8).sum()))) for s in sc[:1]]; j=rng.permutation(m)
            Z=[(s[0],np.where((s[1]>=.8),1-j[s[0]]/m*.1,0)) for s in sc]; Z=[(p,np.where(np.argsort(np.argsort(-q))<k,1.,0.)) for p,q in Z]; G,N,*_=E.run(Z,top=.99,keep=.99); v.append([N[Y==y].mean()*252 for y in np.unique(Y)[1:]])
        v=np.array(v); res[k]=dict(net_year=float(v.mean()),luck_one_year=float(v.std()),share_of_years_behind=float((v<0).mean()))
    out['holding_fewer']=res
F='results/cycle14_checks.json'; J=json.load(open(F)) if os.path.exists(F) else {}; J[tag]=out; json.dump(J,open(F,'w'),indent=1,default=float); print(tag)
for k,v in out.items(): print('  ',k,{a:(round(float(b),4) if not isinstance(b,dict) else {c:round(d,3) for c,d in b.items()}) for a,b in v.items()})
