import numpy as np, pickle, warnings; warnings.filterwarnings('ignore')
O='/home/claude/work/dolt/'; z=np.load(O+'grid7.npz'); day,keys,cu=pickle.load(open(O+'grid7.pkl','rb')); n,m=z['MV'].shape; MV=z['MV']; Cl=z['Cl']; P=np.full((n,m),np.nan,np.float32); P[:-1]=z['FP'][1:]; C=np.zeros((n,m),np.int32); C[:-1]=z['CU'][1:]
norm=lambda t:''.join(c for c in t.upper() if c.isalnum()); d6,use,_=pickle.load(open(O+'meta.pkl','rb')); ix={d:i for i,d in enumerate(day)}; rows=np.array([ix[d] for d in d6]); nk={}
for a,t in enumerate(use): nk.setdefault(norm(t),a)
G6=np.load(O+'adj.npz')['G']; ks=[1.5,2,3,4,5,6,7,8,10,12,15,20,25,30,35,40,50,100]; tab=np.array(ks+[1/k for k in ks]); R=[]
for j,k in enumerate(keys):
    if k not in nk: continue
    g=np.full(n,np.nan); g[rows]=G6[:,nk[k]]; a=np.isfinite(g); g=np.interp(np.arange(n),np.where(a)[0],g[a]); o=np.where(np.isfinite(P[:,j])&np.isfinite(Cl[:,j]))[0]; o=o[np.abs(P[o,j]/Cl[o,j]-1)<.2]
    if len(o)<30: continue
    p=P[o,j].astype(float); x=p[1:]/p[:-1]; cc=C[o,j]
    for a in np.where((x>1.35)|(x<.75))[0]:
        i,q=o[a+1],o[a]; f=tab[np.argmin(np.abs(np.log(x[a]/tab)))]; true=abs(np.log(g[i]/g[q]))>np.log(1.3); s0=np.nanmedian(MV[max(0,q-20):q+1,j]); s1=np.nanmedian(MV[i:i+3,j]); after=np.median(p[a+1:a+6]); before=np.median(p[max(0,a-4):a+1])
        R.append((x[a],f,true,s1/s0 if s0>0 else np.nan,abs(after/before/f-1),abs(x[a]/f-1),cc[a]!=cc[a+1],i-q,p[a]))
R=np.array(R,float); x,f,t,sv,me,te,cg,gap,pr=R.T; print('big jumps',len(R),'true splits',int(t.sum()))
up=f>1.4; dn=~up
def rep(n_,s,base): s=s&base; print(f'{n_:58s} flagged {int(s.sum()):4d} right {t[s].mean() if s.sum() else 0:.2f} found {int((t[s]).sum())}/{int(t[base].sum())}')
rep('up, CUSIP change',cg==1,up); rep('up, CUSIP change, within 25%',(cg==1)&(te<.25),up); rep('up, CUSIP change, ratio>1.9, within 25%, lasting',(cg==1)&(te<.25)&(f>1.9)&(me<.3),up)
for tol in (.03,.06,.1): 
    rep(f'down, within {tol}, lasting, dollar volume<3x',(te<tol)&(me<.15)&(sv*x<3),dn); rep(f'down, within {tol}, lasting, share volume 0.6-2.5x of 1/k',(te<tol)&(me<.15)&(sv*f>.5)&(sv*f<2),dn)
    rep(f'down, same, price before over $20',(te<tol)&(me<.15)&(sv*f>.5)&(sv*f<2)&(pr>20),dn)
print('--- up jumps with CUSIP change not in table')
L=[]
for j,k in enumerate(keys):
    if k not in nk: continue
    g=np.full(n,np.nan); g[rows]=G6[:,nk[k]]; a=np.isfinite(g); g=np.interp(np.arange(n),np.where(a)[0],g[a]); o=np.where(np.isfinite(P[:,j])&np.isfinite(Cl[:,j]))[0]; o=o[np.abs(P[o,j]/Cl[o,j]-1)<.2]
    if len(o)<30: continue
    p=P[o,j].astype(float); x=p[1:]/p[:-1]; cc=C[o,j]
    for a in np.where(x>1.9)[0]:
        if cc[a]!=cc[a+1] and abs(np.log(g[o[a+1]]/g[o[a]]))<np.log(1.3): L.append((k,str(day[o[a]]),str(day[o[a+1]]),round(p[a],2),round(p[a+1],2),round(x[a],2),cu[cc[a]-1],cu[cc[a+1]-1],o[a+1]-o[a],float(np.nanmedian(MV[max(0,o[a]-10):o[a]+1,j])/1e3),float(np.nanmedian(MV[o[a+1]:o[a+1]+10,j])/1e3)))
print(len(L),'same day apart',sum(l[8]<=3 for l in L)); 
for l in L[::max(1,len(L)//28)]: print(l)
print('=== market value rank test on falls'); K=np.load(O+'mcaprank.npy'); W=[]
for j,k in enumerate(keys):
    if k not in nk: continue
    g=np.full(n,np.nan); g[rows]=G6[:,nk[k]]; a=np.isfinite(g); g=np.interp(np.arange(n),np.where(a)[0],g[a]); o=np.where(np.isfinite(P[:,j])&np.isfinite(Cl[:,j]))[0]; o=o[np.abs(P[o,j]/Cl[o,j]-1)<.2]
    if len(o)<30: continue
    p=P[o,j].astype(float); x=p[1:]/p[:-1]
    for a in np.where(x<.75)[0]:
        i,q=o[a+1],o[a]; r0=K[max(0,q-4):q+1,j]; r0=r0[r0>0]; 
        if len(r0)==0 or i-q>5: continue
        f=tab[np.argmin(np.abs(np.log(x[a]/tab)))]; row=[abs(np.log(g[i]/g[q]))>np.log(1.3),abs(x[a]/f-1),p[a],np.nanmedian(MV[i:i+3,j])/max(np.nanmedian(MV[max(0,q-20):q+1,j]),1)*f,f]
        for w in (3,10,25,65): r1=K[i+w:i+w+5,j]; r1=r1[r1>0]; row.append(np.median(r1)-np.median(r0) if len(r1) else np.nan)
        W.append(row)
W=np.array(W,float); t=W[:,0]>0; print('falls',len(W),'true splits',t.sum())
for c,w in zip(range(5,9),(3,10,25,65)): print('days after',w,'rank not lower: splits',round((W[t,c]>=0).mean(),2),'crashes',round((W[~t,c]>=0).mean(),2))
for nm,s in (('within 6%, rank held at 10 days, price over $15, share volume fits',(W[:,1]<.06)&(W[:,6]>=0)&(W[:,2]>15)&(W[:,3]>.4)&(W[:,3]<2.5)),('same, any price',(W[:,1]<.06)&(W[:,6]>=0)&(W[:,3]>.4)&(W[:,3]<2.5)),('same at 65 days',(W[:,1]<.06)&(W[:,8]>=0)&(W[:,2]>15)&(W[:,3]>.4)&(W[:,3]<2.5))): print(nm,'flagged',s.sum(),'right',round(t[s].mean(),2),'found',(t&s).sum(),'/',t.sum())
