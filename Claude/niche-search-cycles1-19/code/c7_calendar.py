import sys; sys.path.insert(0,'code'); import c7_run as R, numpy as np, pickle, json, datetime as dt
A,n,m=R.A,R.n,R.m; f=A.copy(); idx=np.arange(n)[:,None]; lo=R.LO.astype(int); f=np.take_along_axis(A,np.maximum(lo,0),0); f[(lo<0)|(idx-lo>10)]=np.nan
r=np.full((n,m),np.nan); r[1:]=f[1:]/f[:-1]-1; sg=np.take_along_axis(R.SEG,np.maximum(lo,0),0); r[1:][sg[1:]!=sg[:-1]]=np.nan; r=np.clip(r,-1,3)
EL=np.zeros((n,m),bool)
for i in range(300,n-1): 
    if i%5==0: ok=R.univ(i)[0]
    EL[i]=ok if i>=300 and 'ok' in dir() else False
out={}
def port(T,name,dly=0):
    H=np.zeros((n,m),bool)
    for j,i in T: H[i+dly+1:min(n,i+dly+64),j]=True
    a=int(np.searchsorted(R.D,np.datetime64('2012-07-01'))); p=[];b=[];k=[]
    for i in range(a+20,n):
        w=H[i]&np.isfinite(r[i]); u=EL[i-1]&np.isfinite(r[i])
        if w.sum()>=5: p.append(r[i,w].mean()); b.append(r[i,u].mean()); k.append(w.sum())
    p,b=np.array(p),np.array(b); X=np.c_[np.ones(len(b)),b]; c,*_=np.linalg.lstsq(X,p,rcond=None); e=p-X@c; q=5; S=(X*e[:,None]).T@(X*e[:,None])
    for l in range(1,q+1): g=(X[l:]*e[l:,None]).T@(X[:-l]*e[:-l,None]); S+=(1-l/(q+1))*(g+g.T)
    V=np.linalg.inv(X.T@X); t=c[0]/np.sqrt((V@S@V)[0,0]); o=dict(days=len(p),avg_held=round(float(np.mean(k)),1),extra_per_63_days=round(float((p-b).mean()*63),4),alpha_per_63_days=round(float(c[0]*63),4),beta=round(float(c[1]),2),t=round(float(t),2)); out[name]=o; print(name,o,flush=True)
if __name__=='__main__':
    K=pickle.load(open('/home/claude/sec/keep7.pkl','rb')); port([(a['j'],a['i']) for a in K['open_market'][0]],'I1 open-market buys'); port([(a['j'],a['i']) for a in K['all_code_P'][0]],'I1 all code P'); port([(a['j'],a['i']) for a in K['open_market'][0]],'I1 open-market buys, 5 days late',5)
    for k in (32,39): x=pickle.load(open(f'/home/claude/sec/score8_{k}.pkl','rb'))[0]; port([(a['j'],a['i']) for a in x],{32:'Earnings surprise',39:'Cash earners'}[k])
    json.dump(out,open('results/cycle7_calendar_check.json','w'),indent=1)
