import pickle, numpy as np, polars as pl
O='/home/claude/work/dolt/'; days,use,det=pickle.load(open(O+'meta.pkl','rb')); z=dict(np.load(O+'mats.npz')); T={use[j] for _,j,*_ in det}
q=pl.scan_parquet('/home/claude/work/px_to2022.parquet').filter(pl.col('t').is_in(list(T))).select('t','d','close').collect().sort('t','d'); H={t:dict(zip(g['d'],g['close'])) for (t,),g in q.group_by('t')}
ok=0;by=[0,0]
for i,j,k,x,dv in det:
    h=H.get(use[j],{}); a,b=h.get(days[i]),h.get(days[i-1])
    if a and b: s=abs(a/b-1)<.35; by[0]+=s
    else: s=(dv<3) and not (1.4<k<1.6); by[1]+=s
    if s: z['fac'][i,j]*=1/k; ok+=1
n,m=z['Op'].shape; ti={t:i for i,t in enumerate(use)}; D=np.array(days,dtype='datetime64[D]'); G=z['fac']; nd=0
for t,x,am in pl.read_csv(O+'dividend.csv').iter_rows():
    if t in ti and am and am>0:
        i=int(np.searchsorted(D,np.datetime64(x)))
        if 0<i<n and z['prev'][i,ti[t]]>0 and am/z['prev'][i,ti[t]]<.5: G[i,ti[t]]*=1+am/z['prev'][i,ti[t]]; nd+=1
G=np.cumprod(G,axis=0); np.savez(O+'adj.npz',O=(z['Op']*G).astype(np.float64),C=(z['Cl']*G).astype(np.float64),Cl=z['Cl'],DV=(z['Cl']*z['Vo']).astype(np.float32),Hi=z['Hi'],Lo=z['Lo'],G=G)
print('extra splits accepted',ok,'by second source / rule',by,'dividends',nd)
