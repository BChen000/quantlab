import sys, os; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json, datetime as dt; from multiprocessing import Pool; from statistics import NormalDist as ND
f=ND().cdf; tag=os.environ.get('TAG',''); ZA=E.Z; ZB=np.load(E.O+'sig16.npz')['Z']; day=np.array(E.R.day); YY=np.array([d.year for d in day[int(E.F[0])+1:]]); NA=set(E.NEED); NB=set(range(1,11)); ZB=np.where(np.isfinite(ZB),ZB,np.nan)
NM={1:'Low asset growth',2:'Small inventory rise',3:'Small receivables rise',4:'High gross profit',5:'Small debt rise',6:'Rising tax expense',7:'Small capital spending rise',8:'Overhead below sales growth',9:'Rising gross margin',10:'Low net operating assets',11:'No late-filing notice',12:'Few failed deliveries'}
def comp(Z,ks,need,mn,a,src):
    S=np.zeros(len(src)); c=np.zeros(len(src)); cn=np.zeros(len(src))
    for k in ks:
        z=Z[k,a,src]; g=np.isfinite(z)
        if g.sum()<50: continue
        S[g]+=E.rk(z[g]); c[g]+=1; cn[g]+=k in need
    ok=(cn>=mn) if mn>1 else c>=1; return np.where(ok,S/np.maximum(c,1),np.nan)
def score(mode,perm=None):
    out=[]
    for a in range(len(E.F)):
        pos,M=E.CT[a]; src=pos if perm is None else perm[pos]; B=A=None
        if mode in('B','BxA','AB'): B=comp(ZB,range(1,13),NB,4,a,src)
        if mode in('A','AB','BxA'): A=comp(ZA,range(1,12),NA,3,a,src)
        if isinstance(mode,int): s=comp(ZB,(mode,),NB,1,a,src)
        elif mode=='B': s=B
        elif mode=='A': s=A
        elif mode=='AB': u=np.stack([(q-np.nanmean(q))/np.nanstd(q) for q in (A,B)]); s=np.nanmean(u,0)
        else: s=B
        g=np.isfinite(s)
        if mode=='BxA': g&=np.isfinite(A)
        if g.sum()<200: out.append(None); continue
        X=np.c_[M[g],A[g]] if mode=='BxA' else M[g]; b,*_=np.linalg.lstsq(X,s[g],rcond=None); e=s[g]-X@b; out.append((pos[g],np.argsort(np.argsort(e))/len(e)))
    return out
def fk(a):
    mode,s=a; q=score(mode,E.fake(np.random.default_rng(9000+s))); G,N,*_=E.run(q); W,*_=E.run(q,side=-1); return G.mean()*252,W.mean()*252
def res(y,fake,se): fake=np.array(fake); sd=fake.std(ddof=1); return dict(noise_nw=se,noise_fake=sd,fake_mean=fake.mean(),z=y/max(se,sd),p=max(1-f(y/se),1-f((y-max(fake.mean(),0))/sd)))
def full(mode,pool,nf):
    q=score(mode); G,N,T,H,_=E.run(q); W,WN,*_=E.run(q,side=-1); K=np.array(pool.map(fk,[(mode,s) for s in range(nf)],chunksize=5)); D=G-W; h=lambda v:[round(float(v[YY<=2017].mean()*252),4),round(float(v[YY>=2018].mean()*252),4)]
    return dict(held=H.mean(),turnover=T.mean(),cost=(G-N).mean()*252,top_gross=G.mean()*252,top_net=dict(year=N.mean()*252,halves=h(N),**res(N.mean()*252,K[:,0],E.nw(N))),bottom_gross=dict(year=W.mean()*252,halves=h(W),z=W.mean()*252/E.nw(W)),gap=dict(year=D.mean()*252,halves=h(D),**res(D.mean()*252,K[:,0]-K[:,1],E.nw(D)))),q
rd=lambda o:{k:(rd(v) if isinstance(v,dict) else ([round(float(x),4) for x in v] if isinstance(v,list) else round(float(v),4))) for k,v in o.items()}
if __name__=='__main__':
    p=Pool(2); nf=300 if tag=='' else 100; out={}
    if tag=='':
        K=np.array(p.map(fk,[('B',s) for s in range(nf)],chunksize=5)); q=score('B'); G,*_=E.run(q); W,*_=E.run(q,side=-1); u=max((K[:,0]-K[:,1]).std(ddof=1),E.nw(G-W)); v=max(K[:,0].std(ddof=1),E.nw(G)); print('BEFORE LOOKING: smallest gap seen 80% of the time, loose/strict',round(2.4866*u,4),round((3.17+.8416)*u,4),'| top fifth',round(2.4866*v,4),round((3.17+.8416)*v,4),'| chance to see a 4% top edge, strict',round(1-f(3.17-.04/v),2),flush=True)
    for md in (['B','AB','BxA'] if tag=='' else ['B','AB']):
        o,q=full(md,p,nf)
        if tag=='' and md in('B','AB'):
            for l in (1,5): x=E.run(q,lag=l)[1]; o[f'late_{l}']=x.mean()*252
            o['double_cost']=o['top_gross']-2*o['cost']; N=E.run(q)[1]; o['by_year']={str(y):N[YY==y].mean()*252 for y in np.unique(YY)}; s2=[None if s is None else (s[0],np.where(s[1]>=.2,.9,.1)) for s in q]; x=E.run(s2)[1]; o['all_but_bottom_fifth_net']=dict(year=x.mean()*252,z=x.mean()*252/E.nw(x)); lv=E.E_['LV']
            for nm,lo,hi in (('under_1M',0,1e6),('1M_to_5M',1e6,5e6),('over_5M',5e6,1e12)): s3=[None if s is None else (s[0],np.where((np.exp(lv[a][s[0]])>=lo)&(np.exp(lv[a][s[0]])<hi),s[1],0)) for a,s in enumerate(q)]; x=E.run(s3)[1]; o['net_'+nm]=dict(year=x.mean()*252,z=x.mean()*252/E.nw(x))
        out[md]=rd(o); print('\n==',md,flush=True); [print('  ',k,v) for k,v in out[md].items()]
    if tag=='':
        print('\nsingle signals, top minus bottom')
        for k in range(1,13): q=score(k); G,N,*_=E.run(q); W,*_=E.run(q,side=-1); D=G-W; out[NM[k]]=rd(dict(gap=D.mean()*252,z=D.mean()*252/E.nw(D),top_net=N.mean()*252,bottom=W.mean()*252)); print('  ',NM[k],out[NM[k]])
    json.dump(out,open('results/cycle16%s.json'%tag,'w'),indent=1)
