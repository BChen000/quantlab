import sys; sys.path.insert(0,'/home/claude/work/ind/code')
from c6_run import *
N={1:'insider',2:'earnings',3:'backlog',4:'spin',5:'early',6:'unchanged',7:'shrink',8:'13D'}; res={}
def q_t(rows,I):
    g={}
    for a in I: g.setdefault((rows[a][1].year,(rows[a][1].month-1)//3),[]).append(rows[a][3])
    v=np.array([np.mean(x) for x in g.values() if len(x)>=5]); return len(v),round(float(v.mean()),4),round(float(v.mean()/(v.std(ddof=1)/np.sqrt(len(v)))),2),round(float((v>0).mean()),2)
for k in N:
    rows,XS=pickle.load(open(S+f'score6_{k}.pkl','rb')); S0=XS.sum(1); K=XS.shape[1]
    for nm,a,b in (('all',2011,2022),('clean',2019,2022)):
        I=np.array([i for i,r in enumerate(rows) if a<=r[1].year<=b]); x=np.array([r[3] for r in rows])[I]; rng=np.random.default_rng(9); X=XS[I]; s=S0[I]; nu=[]
        for _ in range(2000): p=X[np.arange(len(I)),rng.integers(0,K,len(I))]; nu.append((p-(s-p)/(K-1)).mean())
        nu=np.array(nu); res[f'{N[k]}_{nm}']=dict(n=len(I),per_trade=round(float(x.mean()),4),placebo_p=round(float((1+(nu>=x.mean()).sum())/2001),4),quarters=q_t(rows,I)); print(N[k],nm,res[f'{N[k]}_{nm}'])
sic={}
for f in sorted(glob.glob(S+'fs/*.zip')):
    for c,s in pl.read_csv(zipfile.ZipFile(f).read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['cik','sic'],truncate_ragged_lines=True).iter_rows(): sic[int(c)]=s or ''
t2={}
for c,L in M.items():
    for a,b,t,z0 in L: t2[t]=sic.get(c,t2.get(t,''))
rows,XS=pickle.load(open(S+'score6_2.pkl','rb')); en=lambda t:(t2.get(t,'') or '')[:2] in ('10','12','13','14','29','44','33')
print('\nearnings idea by industry and period')
for nm,a,b in (('2011-2018',2011,2018),('2019-2022',2019,2022)):
    for lab,f in (('energy, mining, metals, shipping',en),('everything else',lambda t:not en(t))):
        I=[i for i,r in enumerate(rows) if a<=r[1].year<=b and f(r[0])]; x=np.array([rows[i][3] for i in I]); s=np.sort(x)[::-1]; res[f'earn_{nm}_{lab}']=dict(n=len(I),mean=round(float(x.mean()),4),median=round(float(np.median(x)),4),without_best1pct=round(float(s[max(1,len(I)//100):].mean()),4),q=q_t(rows,I)); print(nm,lab,res[f'earn_{nm}_{lab}'])
r=[x for x in rows if x[1].year>=2019]; r.sort(key=lambda x:-x[3]); print('biggest',[(x[0],str(x[1]),round(float(x[3]),2)) for x in r[:8]])
json.dump(res,open(R+'results/cycle6_diagnostics.json','w'),indent=1,default=str)
