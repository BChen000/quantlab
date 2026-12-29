import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, datetime as dt, json, csv, engine as e
from scipy.stats import rankdata
R='/home/claude/work/ind/'; C={}
for l in open(R+'data/device_group.txt'):
    p=l.split(); a,f,s=map(int,p[1].split('/')); c=list(map(int,p[2:])); assert sum(c)==s and a+len(c)-1==8091,p[0]; C[p[0]]=({a+i:v for i,v in enumerate(c)},f)
px=e.prices(list(C)); bk=e.basket(); rows=[]
for t,(c,f) in C.items():
    g=lambda q:np.log((c.get(q,0)+5)/(c.get(q-4,0)+5))
    for q in c:
        if q>=f+5 and sum(c.get(q-j,0) for j in range(6))>=20:
            w=e.window(px[t],bk,e.qend(q),30)
            if w: rows.append(dict(t=t,q=q,s=float(g(q)-g(q-1)),avail=e.qend(q),r=w[2],ex=w[3]))
B={}
for x in rows: B.setdefault(x['q'],[]).append((x['s'],x['ex'],x['r'],x['t']))
Q=[q for q in sorted(B) if len(B[q])>=8]; rng=np.random.default_rng(41); IC=[];P=np.zeros(10000);ls=[];top=[];al=[]
for q in Q:
    v=B[q]; s=np.array([x[0] for x in v]); y=np.array([x[1] for x in v]); a=rankdata(s)-(len(s)+1)/2; b=rankdata(y)-(len(y)+1)/2; d=np.sqrt((a@a)*(b@b)); IC.append(a@b/d)
    P+=(a[np.argsort(rng.random((10000,len(s))),axis=1)]@b)/d
    k=len(s)//3; o=np.argsort(s,kind='stable'); ls.append(y[o[-k:]].mean()-y[o[:k]].mean()); top.append(y[o[-k:]].mean()-.01); al.append(y.mean()-.01)
IC=np.array(IC); P/=len(Q); T=IC.mean(); f=lambda x:dict(mean=round(float(np.mean(x)),4),t=round(float(np.mean(x)/(np.std(x,ddof=1)/np.sqrt(len(x)))),2))
h=[q//4<=2016 for q in Q]
res=dict(ret=dict(n=sum(len(B[q]) for q in Q),quarters=len(Q),names=len({x['t'] for x in rows}),rho=round(float(T),4),t=f(IC)['t'],p_pos=float((1+(P>=T-1e-12).sum())/10001),p_two=float((1+(abs(P)>=abs(T)-1e-12).sum())/10001)),to2016=f(IC[np.array(h)]),from2017=f(IC[~np.array(h)]),top_minus_bottom=f(ls),top_third_net=f(top),all_names_net=f(al),null_sd=round(float(P.std()),4),smallest_rho_80pct_power=round(float(2.486*P.std()),3))
json.dump(res,open(R+'results/cycle4.json','w'),indent=1)
with open(R+'results/cycle4_rows.csv','w') as w:
    c=csv.writer(w); c.writerow(['family','ticker','period','signal','available','raw_return','excess_return'])
    for x in rows: c.writerow(['B2',x['t'],x['q'],round(x['s'],5),x['avail'],x['r'],x['ex']])
print(json.dumps(res,indent=1)); print({q:len(B[q]) for q in Q[::8]})
