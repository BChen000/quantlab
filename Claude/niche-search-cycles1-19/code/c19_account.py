import sys; sys.path.insert(0,'code'); import c16_score as S, numpy as np, json, polars as pl; E=S.E; R=E.R; F=E.F.astype(int); Z=np.load(E.O+'sig16.npz')['Z'][4]; SIC=E.SIC//100; n,m=E.n,E.m; r=E.r; lo=R.LO.astype(int); PX=R.PX
def ranks(a):
    ok=E.OK[a]; g=np.where(ok&np.isfinite(Z[a]))[0]; p=np.full(m,np.nan)
    for k in np.unique(SIC[g]):
        h=g[SIC[g]==k]
        if len(h)>=5: p[h]=(np.argsort(np.argsort(Z[a][h],kind='stable'))+.5)/len(h)
    return p
RK=[ranks(a) for a in range(len(F))]
def sim(start,cash=1e4,N=40,cap=4,rng=None,step=3,full=False):
    C=cash; H={}; V=[]; T=0; cost=0; D=[]; L=[]; inv=[]
    for a in range(start,len(F),step):
        i=F[a]; p=RK[a]; val=lambda j:H[j][0]*(H[j][1]); tot=C+sum(v for v in H.values()); keep={j for j in H if np.isfinite(p[j]) and p[j]>=.6}
        for j in [j for j in H if j not in keep]: c=H[j]*np.nan_to_num(E.SP[a][j],nan=.01)/2; C+=H[j]-c; cost+=c; T+=1; L.append((str(R.day[i]),'sell',R.keys[j],round(H[j],2))); del H[j]
        cnt={}; 
        for j in H: cnt[SIC[j]]=cnt.get(SIC[j],0)+1
        cand=np.where(np.isfinite(p)&(p>=.8))[0]; o=cand[np.argsort(-p[cand]-Z[a][cand]*1e-6,kind='stable')] if rng is None else rng.permutation(cand); tgt=tot/N
        for j in o:
            if len(H)>=N or C<tgt*.5: break
            if j in H or cnt.get(SIC[j],0)>=cap: continue
            q=float(PX[lo[i,j],j]); s=int(min(tgt,C)//q)
            if s<1: continue
            c=s*q*np.nan_to_num(E.SP[a][j],nan=.01)/2
            if s*q+c>C: continue
            H[j]=s*q; C-=s*q+c; cost+=c; T+=1; cnt[SIC[j]]=cnt.get(SIC[j],0)+1; L.append((str(R.day[i]),'buy',R.keys[j],round(s*q,2)))
        D.append(len(H)); e=F[a+step] if a+step<len(F) else n-1; inv.append(1-C/tot)
        for x in range(i+1,e+1):
            for j in H: H[j]*=1+float(r[x,j])
            V.append(C+sum(H.values()))
    V=np.array(V); yr=len(V)/252; o=dict(end=round(float(V[-1])),growth_year=round(float((V[-1]/cash)**(1/yr)-1),4),worst_fall=round(float((V/np.maximum.accumulate(V)-1).min()),3),trades_year=round(T/yr,1),cost_total=round(float(cost)),held=round(float(np.mean(D)),1),invested=round(float(np.mean(inv)),3)); return (o,V,L) if full else o
def basket(start):
    P=[]
    for a in range(start,len(F)):
        g=np.isfinite(RK[a]); w=g/g.sum(); e=F[a+1] if a+1<len(F) else n-1
        for x in range(F[a]+1,e+1): P.append((w*r[x]).sum()); w=w*(1+r[x]); w=w/w.sum()
    c=np.cumprod(1+np.array(P)); return dict(end=round(float(1e4*c[-1])),growth_year=round(float(c[-1]**(252/len(c))-1),4),worst_fall=round(float((c/np.maximum.accumulate(c)-1).min()),3)),c
out={}
for s in (0,1,2):
    o,V,L=sim(s,full=True); b,c=basket(s); Y=np.array([d.year for d in np.array(R.day)[F[s]+1:]]); yr=[(int(y),float(V[Y==y][-1]/(V[Y==y][0] if y==Y[0] else V[Y<y][-1])-1),float(c[Y==y][-1]/(c[Y==y][0] if y==Y[0] else c[Y<y][-1])-1)) for y in np.unique(Y)]; o['years_ahead']=sum(u>v for _,u,v in yr[1:]); o['of']=len(yr)-1; out[f'start {R.day[F[s]]}']=dict(account=o,all_ranked=b); print(R.day[F[s]],o,'| all',b); 
    if s==0: out['by_year']={y:[round(u,3),round(v,3)] for y,u,v in yr}; print([(y,round(u*100),round(v*100)) for y,u,v in yr]); pl.DataFrame(L,schema=['date','side','ticker','dollars'],orient='row').write_csv('results/cycle19_account_trades.csv')
G=np.array([sim(0,rng=np.random.default_rng(s))['growth_year'] for s in range(100)]); b=out[list(out)[0]]['all_ranked']['growth_year']; out['random_40']=dict(mean=round(float(G.mean()),4),p10=round(float(np.percentile(G,10)),4),p90=round(float(np.percentile(G,90)),4),share_beating_all=round(float((G>b).mean()),2)); print('random 40 from top fifth',out['random_40']); json.dump(out,open('results/cycle19_account.json','w'),indent=1)
