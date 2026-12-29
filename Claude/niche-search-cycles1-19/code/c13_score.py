import sys; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json, datetime as dt; from multiprocessing import Pool; from statistics import NormalDist as ND
f=ND().cdf; R=E.R; day=np.array(R.day); NM={1:'Net income change',2:'Revenue growth',3:'Deferred revenue growth',4:'Shrinking share count',5:'Operating cash flow',6:'Cash flow above net income',7:'Filed earlier',8:'Report changed little',9:'Insiders buying',10:'New 13D stake',11:'Hidden orders rising'}
def fk(a): ks,s=a; G,N,*_=E.run(E.score(ks,E.fake(np.random.default_rng(5000+s)),need=3 if len(ks)>3 else 1)); return G.mean()*252,N.mean()*252
def full(ks,pool,nf):
    nd=3 if len(ks)>3 else 1; sc=E.score(ks,need=nd); G,N,T,H,con=E.run(sc,det=True); K=np.array(pool.map(fk,[(ks,s) for s in range(nf)],chunksize=5)); se=E.nw(N); y=N.mean()*252; sd=K[:,0].std(ddof=1); pf=1-f((y-max(K[:,0].mean(),0))/sd); pn=1-f(y/se); D=day[int(E.F[0])+1:]; Y=np.array([d.year for d in D]); eq=np.cumsum(N); c=np.sort(con[con!=0])[::-1]; cut=c[int(np.ceil(len(c)*.01)):].sum()/len(D)*252
    o=dict(gross=G.mean()*252,cost=(G-N).mean()*252,net=y,noise_nw=se,noise_fake=sd,fake_mean=K[:,0].mean(),z=y/max(se,sd),p=max(pf,pn),p_fake=pf,p_nw=pn,held=H.mean(),turnover=T.mean(),y2012_2017=N[Y<=2017].mean()*252,y2018_2022=N[Y>=2018].mean()*252,net_without_best1pct=cut-(G-N).mean()*252,worst_drop=float((eq-np.maximum.accumulate(eq)).min()),info_ratio=N.mean()/N.std()*252**.5)
    return {k:round(float(v),4) for k,v in o.items()},sc,N,Y
if __name__=='__main__':
    p=Pool(2); out={}; o,sc,N,Y=full(tuple(range(1,12)),p,300)
    o['double_cost']=o['gross']-2*o['cost']
    for l in (1,5): g,x,*_=E.run(sc,lag=l); o[f'{l}_days_late']=round(float(x.mean()*252),4)
    g,x,*_=E.run(sc,side=-1); o['worst_fifth_gross']=round(float(g.mean()*252),4); o['by_year']={int(u):round(float(N[Y==u].mean()*252),3) for u in np.unique(Y)}
    lv=E.E_['LV']; 
    for nm,lo,hi in (('volume_under_1M',0,1e6),('volume_1M_to_5M',1e6,5e6),('volume_over_5M',5e6,1e12)):
        s2=[None if s is None else (s[0],np.where((np.exp(lv[a][s[0]])>=lo)&(np.exp(lv[a][s[0]])<hi),s[1],0)) for a,s in enumerate(sc)]; g,x,*_=E.run(s2); o[nm]=dict(net=round(float(x.mean()*252),4),gross=round(float(g.mean()*252),4),t=round(float(x.mean()*252/E.nw(x)),2))
    out['47 Combined score']=o; print('47 Combined score'); [print('   ',k,v) for k,v in o.items()]; sys.stdout.flush()
    for k in range(1,12): o,*_=full((k,),p,100); out[f'{47+k} {NM[k]}']=o; print(47+k,NM[k],{q:o[q] for q in ('gross','cost','net','z','p','held','y2012_2017','y2018_2022','net_without_best1pct','noise_nw')},flush=True)
    P=sorted((v['p'],k) for k,v in out.items()); json.dump(out,open('results/cycle13.json','w'),indent=1)
