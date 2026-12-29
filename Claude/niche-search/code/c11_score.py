import sys; sys.path.insert(0,'code'); import json, re, html, csv, collections, datetime as dt, numpy as np, polars as pl
from math import erf
import c7_calendar as K; R=K.R; r=K.r; EL=K.EL; n,m=R.n,R.m
T=[x for x in json.load(open('/home/claude/sec/tot_terms.json')) if x['tick']]; KEEP=set('SHF SNTS NATL OPEN LF NCIT STS THOR CSS BFYT PRNB TBIO CSLT'.split()); why=collections.Counter(); P=[]
for x in T:
    t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',open('/home/claude/sec/tot/'+x['acc'],encoding='latin1').read())))[:90000]; st=bool(re.search(r'prospectus/offer|offer to exchange|transaction consideration',t,re.I))
    if x['tick'] not in KEEP and (x['exchange'] or st): why['stock deal']+=1; continue
    if x['tick']=='ALR' or x['fund']: why['not common stock']+=1; continue
    if x['partial'] or not x['all'] or re.search(r'purchase (?:for cash )?up to \d+(?:\.\d+)?%',t[:25000],re.I): why['not for all shares']+=1; continue
    if x['price'] is None: why['no price']+=1; continue
    P.append(x)
lastlive=np.array([np.where(R.LIVE[:,j])[0].max() if R.LIVE[:,j].any() else -1 for j in range(m)])
def trades(delay=0,mult=1.,count=False):
    H={};E=[];w=collections.Counter()
    for x in P:
        j=R.kj[x['tick']]; i=int(np.searchsorted(R.D,np.datetime64(x['filed']),side='right'))+delay
        if i+2>=n: w['too late']+=1; continue
        e=int(R.NO[i,j]); 
        if e-i>5 or e>=n or e>lastlive[j]: w['no entry price']+=1; continue
        p=float(R.PX[e,j]); v=float(np.nanmedian(R.DV[max(0,e-60):e,j]))
        if not p<x['price']: w['price at or above the offer']+=1; continue
        if p<.5*x['price'] or p<1 or not v>=2e5: w['too small, too cheap or price mismatch']+=1; continue
        if H.get(j,-1)>=e: w['already held']+=1; continue
        z=min(e+126,n-1,lastlive[j] if lastlive[j]<n-6 else n-1); l=int(R.LO[z,j])
        while l>e and R.SEG[l,j]!=R.SEG[e,j]: l=int(R.LO[l-1,j])
        if l<=e: w['no exit price']+=1; continue
        b=R.cost['b']; c=mult*float(np.clip(np.exp(b[0]+b[1]*np.log(p)+b[2]*np.log(v)+b[3]*np.log(R.vol(e,j))),.0005,.15)); g=float(R.A[l,j]/R.A[e,j]-1); H[j]=l
        E.append(dict(ticker=x['tick'],name=x['name'],filed=x['filed'],j=j,e=e,l=l,entry=R.day[e],exit=R.day[l],offer=x['price'],price=round(p,4),last=round(float(R.PX[l,j]),4),discount=x['price']/p-1,ret=g,cost=c,net=g-c,days=l-e,dv=v,ended=bool(l<e+120),held_to_limit=bool(l>=e+120)))
    return E,w
tb=np.zeros(n); q=[(a[0],float(a[1])) for a in csv.reader(open('/home/claude/sec/tbill.csv')) if a[0][:2]=='20' and a[1]]; qd=np.array([np.datetime64(a) for a,_ in q]); qv=np.array([b for _,b in q]); tb=qv[np.clip(np.searchsorted(qd,R.D,side='right')-1,0,len(qv)-1)]/100/252
a0=int(np.searchsorted(R.D,np.datetime64('2012-07-01')))
B=np.array([np.nan if i<a0 else r[i,EL[i-1]&np.isfinite(r[i])].mean() for i in range(n)])
def port(E,cap=.10,lo=None,hi=None):
    W=np.zeros(n);X=np.zeros(n);N=np.zeros(n,int); S=[[] for _ in range(n)]
    for t in E:
        o=np.where(np.isfinite(R.A[t['e']:t['l']+1,t['j']]))[0]+t['e']; pr=R.A[o,t['j']]
        for a,b,c in zip(o[:-1],o[1:],pr[1:]/pr[:-1]-1): S[b].append((c,t))
        for d in range(t['e']+1,t['l']+1): N[d]+=1
    C=np.zeros(n)
    for i in range(1,n):
        if N[i]: w=min(1/N[i],cap); X[i]=w*sum(c for c,_ in S[i]); W[i]=w*N[i]
    for t in E:
        for d in (t['e']+1,t['l']): C[d]+=min(1/max(N[d],1),cap)*t['cost']/2
    y=X+(1-W)*tb-C; s=slice(lo or a0,hi or n); return y[s],B[s],tb[s],W[s],N[s]
def alpha(E,**k):
    y,b,f,W,N=port(E,**k); Y=y-f; Z=np.c_[np.ones(len(b)),b-f]; c,*_=np.linalg.lstsq(Z,Y,rcond=None); e=Y-Z@c; S=(Z*e[:,None]).T@(Z*e[:,None])
    for l in range(1,6): g=(Z[l:]*e[l:,None]).T@(Z[:-l]*e[:-l,None]); S+=(1-l/6)*(g+g.T)
    V=np.linalg.inv(Z.T@Z); t=c[0]/np.sqrt((V@S@V)[0,0]); eq=np.cumprod(1+y); dd=(eq/np.maximum.accumulate(eq)-1).min(); yr=len(y)/252; eb=np.cumprod(1+b)
    return dict(alpha_year=round(float(c[0]*252),4),t=round(float(t),2),p=round(.5*(1-erf(t/2**.5)),5),beta=round(float(c[1]),3),return_year=round(float(eq[-1]**(1/yr)-1),4),tbill_year=round(float(np.prod(1+f)**(1/yr)-1),4),vol_year=round(float(y.std()*252**.5),4),sharpe=round(float(Y.mean()/Y.std()*252**.5),2),worst_drop=round(float(dd),4),basket_year=round(float(eb[-1]**(1/yr)-1),4),basket_worst_drop=round(float((eb/np.maximum.accumulate(eb)-1).min()),4),avg_invested=round(float(W.mean()),3),avg_open=round(float(N.mean()),1),max_open=int(N.max()))
def desc(E):
    x=np.array([t['net'] for t in E]); s=np.sort(x)[::-1]; k=max(1,int(np.ceil(len(x)*.01))); se=x.std()/len(x)**.5; return dict(n=len(x),mean_net=round(float(x.mean()),4),t=round(float(x.mean()/se),2),median_net=round(float(np.median(x)),4),wins=round(float((x>0).mean()),3),avg_days=round(float(np.mean([t['days'] for t in E])),1),avg_cost=round(float(np.mean([t['cost'] for t in E])),4),avg_discount=round(float(np.mean([t['discount'] for t in E])),4),without_best1pct=round(float(s[k:].mean()),4),still_listed_after_126=int(sum(t['held_to_limit'] for t in E)))
if __name__=='__main__':
    E,w=trades(); E=[t for t in E if t['e']>=a0-1]; out=dict(dropped=dict(why),skipped=dict(w),trades=desc(E),main=alpha(E)); c18=int(np.searchsorted(R.D,np.datetime64('2018-01-01'))); out['2012-2017']=alpha(E,hi=c18); out['2018-2022']=alpha(E,lo=c18); srt=sorted(E,key=lambda t:-t['net']); k=int(np.ceil(len(E)*.01)); out['without_best_1pct']=alpha(srt[k:]); out['without_best_5pct']=alpha(srt[int(np.ceil(len(E)*.05)):]); 
    for nm,a in (('one_day_late',dict(delay=1)),('three_days_late',dict(delay=3)),('double_cost',dict(mult=2.))): e2=[t for t in trades(**a)[0] if t['e']>=a0-1]; out[nm]=dict(**alpha(e2),mean_net=desc(e2)['mean_net'],n=len(e2))
    for nm,lo,hi in (('gap_under_1pct',0,.01),('gap_1_to_5pct',.01,.05),('gap_over_5pct',.05,9)): z=[t for t in E if lo<=t['discount']<hi]; out[nm]=desc(z) if len(z)>9 else dict(n=len(z))
    for nm,lo,hi in (('volume_under_5M',0,5e6),('volume_over_5M',5e6,1e15)): z=[t for t in E if lo<=t['dv']<hi]; out[nm]=desc(z)
    out['worst']=[(t['ticker'],str(t['entry']),round(t['net'],3),t['offer'],t['price'],t['last']) for t in srt[::-1][:10]]; out['best']=[(t['ticker'],str(t['entry']),round(t['net'],3),t['offer'],t['price'],t['last']) for t in srt[:8]]; out['by_year']={y:[len(z),round(float(np.mean(z)),4)] for y in range(2012,2023) if (z:=[t['net'] for t in E if t['entry'].year==y])}
    json.dump(out,open('results/cycle11.json','w'),indent=1,default=str); pl.DataFrame([{a:(str(b) if isinstance(b,dt.date) else b) for a,b in t.items() if a not in('j','e','l')} for t in E]).write_csv('results/cycle11_deals.csv')
    for a,b in out.items(): print(a,b)
