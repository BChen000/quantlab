import sys, os; sys.path.insert(0,'code'); import c16_score as S, numpy as np, json; E=S.E; YY=S.YY; from multiprocessing import Pool
if __name__=='__main__':
    p=Pool(2); tag=S.tag; o,q=S.full(4,p,200 if tag else 200)
    o['ranked']=float(np.mean([len(s[0]) for s in q if s is not None]))
    if not tag:
        G,N,*_=E.run(q); W,WN,*_=E.run(q,side=-1); o['by_year_net_top']={str(y):N[YY==y].mean()*252 for y in np.unique(YY)}; o['by_year_gap']={str(y):(G-W)[YY==y].mean()*252 for y in np.unique(YY)}
        for l in (1,5,21): x=E.run(q,lag=l)[1]; o[f'late_{l}_net']=x.mean()*252
        o['double_cost_net']=o['top_gross']-2*o['cost']; lv=E.E_['LV']
        for nm,lo,hi in (('under_1M',0,1e6),('1M_to_5M',1e6,5e6),('over_5M',5e6,1e12)): s3=[None if s is None else (s[0],np.where((np.exp(lv[a][s[0]])>=lo)&(np.exp(lv[a][s[0]])<hi),s[1],0)) for a,s in enumerate(q)]; x=E.run(s3)[1]; o['net_'+nm]=dict(year=x.mean()*252,z=x.mean()*252/E.nw(x))
        bio=np.isin(E.SIC,[2833,2834,2835,2836,8731]); s4=[]
        for s in q:
            if s is None: s4.append(None); continue
            k=~bio[s[0]]; v=s[1][k]; s4.append((s[0][k],np.argsort(np.argsort(v))/k.sum()))
        G2,N2,*_=E.run(s4); W2,*_=E.run(s4,side=-1); o['no_biotech']=dict(gap=(G2-W2).mean()*252,z=(G2-W2).mean()*252/E.nw(G2-W2),top_net=N2.mean()*252,z_top=N2.mean()*252/E.nw(N2),bottom=W2.mean()*252)
        A=E.R.A; lo=E.R.LO.astype(int); idx=np.arange(E.n)[:,None]; f=np.take_along_axis(A,np.maximum(lo,0),0); f[(lo<0)|(idx-lo>10)]=np.nan; u=np.zeros((E.n,E.m),np.float32); u[1:]=np.nan_to_num(np.clip(f[1:]/f[:-1]-1,-1,20)); sg=np.take_along_axis(E.R.SEG,np.maximum(lo,0),0); u[1:][sg[1:]!=sg[:-1]]=0; ex=np.where(u>1,u-1,0)
        def extra(sd):
            w=np.zeros(E.m); t=0; nd=0
            for a,i in enumerate(E.F):
                pos,pp=q[a]; pp=pp if sd==1 else 1-pp; held=w[pos]>0; k=(pp>=.8)|(held&(pp>=.6)); w=np.zeros(E.m); w[pos[k]]=1/k.sum(); e=int(E.F[a+1]) if a+1<len(E.F) else E.n-1
                for x in range(int(i)+1,e+1): t+=(w*ex[x]).sum(); nd+=1; w=w*(1+E.r[x]); y=w.sum(); w=w/y if y>0 else w
            return t/nd*252
        o['gap_without_cap']=o['gap']['year']+extra(1)-extra(-1)
        ZA=S.ZA; s5=[]
        for a in range(len(E.F)):
            pos,M=E.CT[a]; b=S.comp(S.ZB,(4,),S.NB,1,a,pos); c=S.comp(ZA,range(1,12),S.NA,3,a,pos); g=np.isfinite(b)&np.isfinite(c); X=np.c_[M[g],c[g]]; k,*_=np.linalg.lstsq(X,b[g],rcond=None); e=b[g]-X@k; s5.append((pos[g],np.argsort(np.argsort(e))/g.sum()))
        G3,N3,*_=E.run(s5); W3,*_=E.run(s5,side=-1); o['after_removing_score_A']=dict(gap=(G3-W3).mean()*252,z=(G3-W3).mean()*252/E.nw(G3-W3),top_net=N3.mean()*252)
        def grow(sd):
            w=np.zeros(E.m); P=[]
            for a,i in enumerate(E.F):
                pos,pp=q[a]; pp=pp if sd==1 else 1-pp; held=w[pos]>0; k=(pp>=.8)|(held&(pp>=.6)); nw=np.zeros(E.m); nw[pos[k]]=1/k.sum(); t=(np.abs(nw-w)*np.nan_to_num(E.SP[a],nan=.01)).sum()/2; w=nw; e=int(E.F[a+1]) if a+1<len(E.F) else E.n-1
                for x in range(int(i)+1,e+1): P.append((w*E.r[x]).sum()-(t if x==int(i)+1 else 0)); w=w*(1+E.r[x]); y=w.sum(); w=w/y if y>0 else w
            P=np.array(P); c=np.cumprod(1+P); return float(c[-1]**(252/len(P))-1),float((c/np.maximum.accumulate(c)-1).min())
        a,b=grow(1),grow(-1); o['actual']=dict(top_growth_year=a[0],top_worst_fall=a[1],bottom_growth_year=b[0],bottom_worst_fall=b[1])
    o=S.rd(o); json.dump(o,open('results/cycle17%s.json'%tag,'w'),indent=1); [print(k,v) for k,v in o.items()]
