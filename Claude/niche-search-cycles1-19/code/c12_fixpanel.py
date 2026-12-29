import numpy as np, pickle, json
O='/home/claude/work/dolt/'
def fix(src,dst):
    z=dict(np.load(O+src)); PX,LIVE,SEG=z['PX'],z['LIVE'],z['SEG']; n,m=PX.shape; info=dict(ends=0,stale=0,real_otc=0,no_later_price=0,cells_removed=0); G=[];day,keys,_=pickle.load(open(O+'grid7.pkl','rb')); ex=[]
    for j in range(m):
        w=np.where(LIVE[:,j])[0]
        if len(w)==0: continue
        cut=np.where(np.diff(w)>10)[0]; E=[(w[c],w[c+1]) for c in cut]+([(w[-1],n)] if w[-1]<n-6 else [])
        for a,b in E:
            info['ends']+=1; o=a+1+np.where(np.isfinite(PX[a+1:b,j]))[0]
            if len(o)==0: info['no_later_price']+=1; continue
            f=o[:12]; v=np.round(PX[f,j],4); u=len(np.unique(v)); last=np.where(np.isfinite(PX[:a+1,j]))[0]
            if u<=2 or (len(f)>=6 and np.unique(v,return_counts=True)[1].max()>=.7*len(f)):
                info['stale']+=1; info['cells_removed']+=len(o)
                if len(last) and a-last[-1]<=5: g=float(PX[o[0],j]/PX[last[-1],j]-1); G.append(g); ex.append((keys[j],str(day[a]),round(float(PX[last[-1],j]),2),round(float(PX[o[0],j]),2)))
                PX[o,j]=np.nan
            else: info['real_otc']+=1
    ok=np.isfinite(PX); z['A'][~ok]=np.nan; I=np.arange(n)[:,None]; z['LO']=np.maximum.accumulate(np.where(ok,I,-1),0).astype(np.int16); z['NO']=np.minimum.accumulate(np.where(ok,I,n)[::-1],0)[::-1].astype(np.int16); z['PX']=PX; np.savez(O+dst,**z); G=np.array(G); info.update(false_change_mean=round(float(G.mean()),4),false_change_median=round(float(np.median(G)),4),share_off_over_5pct=round(float((np.abs(G)>.05).mean()),3),share_down=round(float((G<-.01).mean()),3),share_up=round(float((G>.01).mean()),3)); return info,ex
a,ex=fix('panel7.npz','panel12.npz'); print(a); rng=np.random.default_rng(3); [print(ex[i]) for i in rng.choice(len(ex),14,replace=False)]
b,_=fix('panel7up.npz','panel12up.npz'); json.dump(dict(main=a,upper=b),open('results/cycle12_stale_price_fix.json','w'),indent=1)
