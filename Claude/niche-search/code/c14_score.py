import sys, os; sys.path.insert(0,'code'); import c13_score as S, c13_engine as E, numpy as np, json; from multiprocessing import Pool; from statistics import NormalDist as ND
f=ND().cdf; ks=tuple(range(1,12)); tag=os.environ.get('TAG','')
def tr(a):
    _,s=a; sc=E.score(ks,E.fake(np.random.default_rng(5000+s))); G,N,T,H,con=E.run(sc,det=True); c=np.sort(con[con!=0])[::-1]; k=int(np.ceil(len(c)*.01)); return c[k:].sum()/len(G)*252,c[k:-k].sum()/len(G)*252
if __name__=='__main__':
    p=Pool(2); F='results/cycle14.json'; out=json.load(open(F)) if os.path.exists(F) else {}
    if tag=='':
        sc=E.score(ks); G,N,T,H,con=E.run(sc,det=True); c=np.sort(con[con!=0])[::-1]; k=int(np.ceil(len(c)*.01)); K=np.array(p.map(tr,[(0,s) for s in range(60)])); a,b=c[k:].sum()/len(G)*252,c[k:-k].sum()/len(G)*252; out['trim']=dict(best1_removed=a,best1_fake_mean=K[:,0].mean(),both_removed_gross=b,both_fake_mean=K[:,1].mean(),both_fake_noise=K[:,1].std(ddof=1),both_z=(b-K[:,1].mean())/K[:,1].std(ddof=1))
    else:
        o,sc,N,Y=S.full(ks,p,200); G,*_=E.run(sc); se=E.nw(G); g=G.mean()*252; o['p_gross']=max(1-f(g/se),1-f((g-max(o['fake_mean'],0))/o['noise_fake'])); o['noise_gross_nw']=se; o['gross_y2012_2017']=G[Y<=2017].mean()*252; o['gross_y2018_2022']=G[Y>=2018].mean()*252; w,*_=E.run(sc,side=-1); o['worst_fifth_gross']=w.mean()*252; o['chance_to_see_4pct_loose']=1-f(1.645-.04/max(se,o['noise_fake'])); out[tag]=o; o['median_eligible']=float(np.median(E.OK.sum(1)))
    out={k:{a:round(float(b),4) for a,b in v.items()} for k,v in out.items()}; json.dump(out,open(F,'w'),indent=1); [print(k,v) for k,v in out.items()]
