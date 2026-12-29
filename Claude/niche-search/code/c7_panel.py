import numpy as np, pickle, polars as pl, warnings, gc, json, sys, datetime as dt; warnings.filterwarnings('ignore')
UP=len(sys.argv)>1; O='/home/claude/work/dolt/'; z=np.load(O+'grid7.npz'); day,keys,cu=pickle.load(open(O+'grid7.pkl','rb')); n,m=z['MV'].shape; yr=np.array([d.year for d in day]); q=np.array([d.year*4+(d.month-1)//3 for d in day]); info={}
MV=z['MV']; Cl=z['Cl']; Vo=z['Vo']; Op=z['Op']; Hi=z['Hi']; Lo=z['Lo']; P=np.full((n,m),np.nan,np.float32); P[:-1]=z['FP'][1:]; C=np.zeros((n,m),np.int32); C[:-1]=z['CU'][1:]; Cl[~(Cl>0)]=np.nan
norm=lambda t:''.join(c for c in t.upper() if c.isalnum()); d6,use,_=pickle.load(open(O+'meta.pkl','rb')); ix={d:i for i,d in enumerate(day)}; rows=np.array([ix[d] for d in d6]); nk={}; 
for a,t in enumerate(use): nk.setdefault(norm(t),a)
G6=np.load(O+'adj.npz')['G']; G=np.ones((n,m))
for j,k in enumerate(keys):
    if k in nk: g=np.full(n,np.nan); g[rows]=G6[:,nk[k]]; a=np.isfinite(g); g=np.interp(np.arange(n),np.where(a)[0],g[a]) if a.sum()!=n else g; G[:,j]=g
del G6; gc.collect(); dropped=0; typo=0; cols=[]
for j in range(m):
    p=P[:,j]; o=np.where(np.isfinite(p))[0]
    if len(o)>2:
        v=p[o]; a=np.abs(np.log(v[1:-1]/v[:-2]))>np.log(1.5); b=np.abs(np.log(v[1:-1]/v[2:]))>np.log(1.5); c=np.abs(np.log(v[2:]/v[:-2]))<np.log(1.2); w=o[1:-1][a&b&c]; p[w]=np.nan; typo+=len(w)
    c=np.where(np.isfinite(p)&np.isfinite(Cl[:,j]))[0]
    if len(c)==0: continue
    bad=(np.abs(p[c]/Cl[c,j]-1)>.2).astype(float); s=np.convolve(bad,np.ones(5),'same')/np.convolve(np.ones(len(c)),np.ones(5),'same')>.5
    if s.any():
        near=np.clip(np.searchsorted(c,np.arange(n)),0,len(c)-1); left=np.clip(near-1,0,len(c)-1); near=np.where(np.abs(c[left]-np.arange(n))<=np.abs(c[near]-np.arange(n)),left,near); k=s[near]; dropped+=int((k&np.isfinite(Cl[:,j])).sum()); cols.append(keys[j])
        for X in (Cl,Vo,Op,Hi,Lo): X[k,j]=np.nan
        l=np.log(G[:,j]); st=np.diff(l,prepend=l[0]); st[k]=0; G[:,j]=np.exp(np.cumsum(st))
info.update(dolthub_cells_dropped=dropped,tickers_with_wrong_company=len(cols),sec_price_typos=typo)
D=np.isfinite(Cl); ks=0; PX=np.where(D,Cl,P); obs=np.isfinite(PX)
VR=np.ones(n)
for a in np.unique(q): w=q==a; g=np.isfinite(Vo[w])&(Vo[w]>0)&(MV[w]>0); VR[w]=np.median(Vo[w][g]/MV[w][g]) if g.sum()>1000 else 1.8
idx=np.arange(n)[:,None]; LO=np.maximum.accumulate(np.where(obs,idx,-1),0).astype(np.int16); carr=np.take_along_axis(PX,np.maximum(LO,0).astype(np.int64),0); carr[(LO<0)|(idx-LO>5)]=np.nan
V=np.where(np.isfinite(Vo),Vo,MV*VR[:,None].astype(np.float32)); DV=(V*carr).astype(np.float32)
sr=pl.read_parquet('/home/claude/sec/splitratio.parquet').filter(pl.col('tag').str.contains('SplitConversionRatio')); RT={}
for c,f,v in sr.select('cik','filed','v').iter_rows(): RT.setdefault(c,[]).append((f,v if v>1 else 1/v))
sm=pl.read_parquet('/home/claude/sec/symmap.parquet').group_by('k','cik').agg(pl.col('d').min().alias('a'),pl.col('d').max().alias('b')); SM={}
for k,c,a,b in sm.iter_rows(): SM.setdefault(k,[]).append((a,b,c))
def ratio(j,d): 
    c=[x for x in SM.get(keys[j],[]) if x[0]-dt.timedelta(400)<=d<=x[1]+dt.timedelta(400)]; return [v for x in c for f,v in RT.get(x[2],[]) if d-dt.timedelta(30)<=f<=d+dt.timedelta(400) and v>1.2]
SEG=np.zeros((n,m),np.int16); ns=dict(rev_sec=0,rev_near=0,fwd_sec=0,unclear=0); brk=0; cus6=np.array(['']+[c[:6] for c in cu]); H=np.zeros((n,m),np.float32); LOG=[]
for j in range(m):
    o=np.where(obs[:,j])[0]
    if len(o)<2: continue
    pr=PX[o,j].astype(float)*G[o,j]; cc=C[o,j]; h=np.zeros(n); sg=np.zeros(n,np.int16); known=np.where(cc>0)[0]; ch=np.zeros(len(o),bool); nw=np.zeros(len(o),bool)
    if len(known)>1: kc=cus6[cc[known]]; ch[known[1:][kc[1:]!=kc[:-1]]]=True; nw[known[1:][(cc[known][1:]!=cc[known][:-1])&(kc[1:]==kc[:-1])]]=True
    x=pr[1:]/pr[:-1]
    for a in np.where((x>1.6)|(x<.72)|ch[1:])[0]:
        i,p=o[a+1],o[a]; s=False
        if x[a]>1.6 and nw[a+1:a+12].any() and not ch[a+1:a+12].any():
            r=[v for v in ratio(j,day[i]) if abs(np.log(v/x[a]))<np.log(1.3)]; k=min(r,key=lambda v:abs(np.log(v/x[a]))) if r else max(2,round(x[a])); s=True; ns['rev_sec' if r else 'rev_near']+=1; h[i]-=np.log(k); LOG.append((keys[j],str(day[i]),round(float(x[a]),3),float(k),'reverse'))
        elif x[a]<.72:
            r=[v for v in ratio(j,day[i]) if abs(x[a]*v-1)<.12]
            if r: k=min(r,key=lambda v:abs(np.log(v*x[a]))); s=True; ns['fwd_sec']+=1; h[i]+=np.log(k); LOG.append((keys[j],str(day[i]),round(float(x[a]),3),float(k),'forward'))
            elif PX[p,j]>15 and i-p<=5 and min(abs(x[a]*k-1) for k in (1.5,2,3,4,5))<.06:
                ns['unclear']+=1; k=min((1.5,2,3,4,5),key=lambda k:abs(x[a]*k-1)); LOG.append((keys[j],str(day[i]),round(float(x[a]),3),float(k),'unclear'))
                if UP: s=True; h[i]+=np.log(k)
        if ch[a+1] and not s and (i-p>5 or abs(np.log(x[a]))>np.log(1.5)): sg[i]=1; brk+=1
    H[:,j]=np.cumsum(h); SEG[:,j]=np.cumsum(sg)
A=(PX*G*np.exp(H)).astype(np.float64); NO=np.minimum.accumulate(np.where(obs,idx,n)[::-1],0)[::-1].astype(np.int16)
info.update(**ns,new_company_on_old_ticker=brk,cells_from_dolthub=int(D.sum()),cells_from_sec_only=int((obs&~D).sum()))
np.savez(O+('panel7up.npz' if UP else 'panel7.npz'),A=A,PX=PX,DV=DV,LO=LO,NO=NO,SEG=SEG,LIVE=np.isfinite(MV),Hi=Hi,Lo=Lo,OpA=(Op*G*np.exp(H)).astype(np.float64),C=C,D=D); print(info); json.dump(info,open('results/cycle7_panel_info%s.json'%('_upper' if UP else ''),'w'),indent=1); pl.DataFrame(LOG,schema=['ticker','date','price_ratio','split','kind'],orient='row').write_csv('results/cycle7_splits%s.csv'%('_upper' if UP else ''))
lr=np.abs(np.diff(np.log(np.where(obs,A,np.nan)),axis=0)); print('one-day moves over 4x: DoltHub',int(((lr>np.log(4))&D[1:]&D[:-1]).sum()),'SEC-only',int(((lr>np.log(4))&~(D[1:]&D[:-1])&obs[1:]&obs[:-1]).sum()))
