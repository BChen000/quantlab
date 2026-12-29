import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, pickle, json, datetime as dt, os
S='/home/claude/sec/'; E=pickle.load(open(S+'events8.pkl','rb')); N={32:'Double earnings surprise',33:'Backlog growth',34:'Spin-offs',35:'Early filers',36:'Unchanged reports',37:'Shrinking share count',38:'New 13D stakes',39:'Cash earners',40:'First dividend',41:'Company buyback offers',42:'Hidden buying',43:'Federal contract jump'}
want=[int(a) for a in sys.argv[1:]] or sorted(E); base=R.univ; F='results/cycle8.json'; out=json.load(open(F)) if os.path.exists(F) else {}
def spin(i):
    b=i-1; v=np.nanmedian(R.DV[i-20:i],axis=0); a=R.LO[b].astype(int); ok=(a>=0)&(b-a<=5)&(b-R.LS[b]<=5); c=np.where(ok,R.PX[np.maximum(a,0),R.J],np.nan); e=R.NO[i].astype(int); ok&=(c>=2)&(v>=2e5)&(v<=2e7)&(e<R.n)&(e-i<=5); lv=np.log(np.where(v>0,v,np.nan)).astype(np.float32); return ok,lv,np.where(np.isfinite(lv),lv,0),c.astype(np.float32)
for k in want:
    for t in R.TAG: R.TAG[t]=0
    if len(E[k][0])==4:
        L=[];la={}
        for j,i,q,d in sorted(E[k],key=lambda x:x[1]):
            if q in la and (d-la[q]).days<90: continue
            la[q]=d; L.append((int(j),int(i),q,d))
        c=dict(raw=len(E[k]))
    else: L,c=R.place(E[k],180 if k==41 else 90)
    R.univ=spin if k==34 else base; R.cache.clear(); c,r,X=R.evaluate(L,c,delays=(5,)); a=R.stats(r,X); a=dict(name=N[k],counts=c,exits=dict(R.TAG),**a)
    if len(r)>=60: a['y2012_2017']=R.stats(r,X,lambda q:q['day'].year<2018); a['y2018_2022']=R.stats(r,X,lambda q:q['day'].year>=2018); a['clean_2019_2022']=R.stats(r,X,lambda q:q['day'].year>=2019)
    out[str(k)]=a; json.dump(out,open(F,'w'),indent=1,default=str); pickle.dump((r,X),open(S+f'score8_{k}.pkl','wb')); R.univ=base
    print(k,N[k],c,'\n   ',{q:a.get(q) for q in ('n','gap','p_gross','cost','net','p_net','median_net','win_rate','net_without_best1','open','d5')}); print('    12-17',{q:a.get('y2012_2017',{}).get(q) for q in('n','net','p_net')},'18-22',{q:a.get('y2018_2022',{}).get(q) for q in('n','net','p_net')},'19-22',{q:a.get('clean_2019_2022',{}).get(q) for q in('n','net','p_net')},flush=True)
