import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, datetime as dt, json, csv, engine as e
from scipy.stats import rankdata
R='/home/claude/work/ind/'; rev={}
for f in ('data/revenue_c1.txt','data/revenue_c2.txt','data/revenue_c3.txt'):
    for l in open(R+f):
        p=l.split(); d={}; assert sum(int(x.split(':')[1]) for x in p[2:])==int(p[1]),p[0]
        for x in p[2:]:
            a,v=x.split(':'); D=dt.date(2000+int(a[:2]),int(a[2:4]),int(a[4:]))
            for i in (e.qidx(D)-1,e.qidx(D)):
                if abs((e.qend(i)-D).days)<=10: d.setdefault(i,int(v))
        rev[p[0]]=d
yoy=lambda t,q:np.log(rev[t][q]/rev[t][q-4]) if rev[t].get(q,0)>0 and rev[t].get(q-4,0)>0 else None
def dg(t,q):
    a,b=yoy(t,q),yoy(t,q-1); return None if a is None or b is None else a-b
bk=e.basket(); px=e.prices(['RICK','PLOW','CMP','CSV','SCI','MATW'])
S={}
for f in ('cycle1_rows.csv','cycle2_rows.csv'):
    for r in csv.DictReader(open(R+'results/'+f)):
        if r['family'] in 'CDE': S[(r['family'],r['ticker'],int(r['period']))]=(float(r['signal']),float(r.get('signal_business') or r['signal']),dt.date.fromisoformat(r['available']))
K8={}
for l in open(R+'data/earnings_8k.txt'):
    p=l.split(); K8[p[0]]=[dt.date(2000+int(x[:2]),int(x[2:4]),int(x[4:])) for x in p[1:]]
res={}; out=[]
def ret(t,i,j):
    d,o=px[t]; b=1.0
    for k in range(i+1,j+1): b*=1+bk.get(d[k],0.0)
    return o[j]/o[i]-1,o[j]/o[i]-b
J=[]
for (f,t,q),(s,_,av) in sorted(S.items()):
    qe=e.qend(q); c=[x for x in K8[t] if 3<=(x-qe).days<=75]
    if not c: continue
    D=np.array(px[t][0],dtype='datetime64[D]'); i=int(np.searchsorted(D,np.datetime64(c[0]),side='left'))
    if i-1<0 or i+2>=len(D) or px[t][0][i-1]<=av: continue
    r,x=ret(t,i-1,i+2); J.append(dict(t=t,s=s,avail=av,r=r,ex=x,q=q)); out.append(['J',t,q,s,c[0],r,x])
def grp(rows,k='ex'):
    g={}
    for x in rows: g.setdefault(x['t'],[]).append((x['s'],x[k]))
    return g
res['J']=dict(ret=e.pooled(grp(J),seed=31),halves=e.halves(J),long_pos=e.trades(J,1))
sn={}
for l in open(R+'data/snow2m.txt'):
    p=l.split(); v=p[1:-1]; assert len(v)==42 and sum(sum(map(int,x.split('/'))) for x in v)==int(p[-1][4:]),p[0]
    for i,x in enumerate(v):
        a,n=map(int,x.split('/')); sn[(p[0],(2002+i//2)*4+(0 if i%2==0 else 3))]=(a/10,n)
st=sorted({k[0] for k in sn}); ok=lambda s,q:sn.get((s,q),(0,0))[1]>=.85*(59 if q%4==0 else 61); L=[]
def early(t,q,s,av):
    w=e.window(px[t],bk,av,30)
    if w: L.append(dict(t=t,s=s,avail=av,r=w[2],ex=w[3],q=q)); out.append(['L',t,q,s,av,w[2],w[3]])
for y in range(2003,2023):
    for q in (y*4,y*4+3):
        u=[s for s in st if ok(s,q) and ok(s,q-4)]
        if len(u)<5: continue
        s=float(np.log((sum(sn[(k,q)][0] for k in u)+10)/(sum(sn[(k,q-4)][0] for k in u)+10)))
        for t in ('PLOW','CMP'): early(t,q,s,dt.date(y,3,1)-dt.timedelta(1) if q%4==0 else dt.date(y,11,30))
de={}
for l in open(R+'data/deaths5w.txt'):
    p=l.split(); de[p[0]]={(2000+int(x[:2]))*4+int(x[3])-1:int(x.split(':')[1]) for x in p[1:-1]}; assert sum(de[p[0]].values())==int(p[-1][4:])
def dy(q):
    k='A' if q<=2016*4+2 else 'B'
    return np.log(de[k][q]/de[k][q-4]) if q in de[k] and q-4 in de[k] else None
for q in range(2003*4+1,2022*4+4):
    a,b=dy(q),dy(q-1)
    if a is None or b is None: continue
    y,i=divmod(q,4); early('CSV',q,float(a-b),dt.date(y,i*3+3,1)-dt.timedelta(1))
res['L']=dict(ret=e.pooled(grp(L),seed=32),halves=e.halves(L),long_pos=e.trades(L,1))
Kr=[];Kb={}
for (f,t,q),(s,_,av) in sorted(S.items()):
    if f!='E': continue
    for u in ('SCI','MATW'):
        w=e.window(px[u],bk,av,30); b=dg(u,q)
        if w: Kr.append(dict(t=u,s=s,avail=av,r=w[2],ex=w[3],q=q)); out.append(['K',u,q,s,av,w[2],w[3]])
        if b is not None: Kb.setdefault(u,[]).append((s,b))
res['K']=dict(ret=e.pooled(grp(Kr),seed=33),halves=e.halves(Kr),long_pos=e.trades(Kr,1),biz=e.pooled(Kb,seed=34))
M=[]
for (f,t,q),(s,_,av) in S.items():
    d=px[t][0]; D=np.array(d,dtype='datetime64[D]'); y,i=divmod(q,4); a=int(np.searchsorted(D,np.datetime64(dt.date(y,i*3+1,1)))); b=int(np.searchsorted(D,np.datetime64(e.qend(q)),side='right'))
    if a==0 or b>=len(D): continue
    M.append(dict(f=f,t=t,s=s,ex=ret(t,a,b)[1]))
res['M1']={f:{k:e.pooled(grp([x for x in M if x['f']==f]),seed=35).get(k) for k in ('n','rho','p_pos')} for f in 'CDE'}
def resid(y,x):
    y,x=rankdata(y),rankdata(x); x=x-x.mean(); return y-y.mean()-x*(x@y)/(x@x)
B={}
for (f,t,q),(_,s,av) in sorted(S.items()):
    b=yoy(t,q) if f=='D' else dg(t,q)
    if b is not None: B.setdefault(f,[]).append((t,q,s,b,(yoy(t,q-1) if f=='D' else dg(t,q-1))))
o={}
for f,r in B.items():
    G=lambda c:{t:[(x[2],x[3]) for x in r if x[0]==t and c(x)] for t in {x[0] for x in r}}
    z={}
    for t in {x[0] for x in r}:
        a=[x for x in r if x[0]==t and x[4] is not None]
        z[t]=list(zip(resid([x[2] for x in a],[x[4] for x in a]),resid([x[3] for x in a],[x[4] for x in a])))
    f3=lambda g:{k:e.pooled(g,seed=36,minobs=8).get(k) for k in ('n','rho','p_pos')}
    o[f]=dict(all=f3(G(lambda x:True)),no_2020_21=f3(G(lambda x:x[1]//4 not in (2020,2021))),to2016=f3(G(lambda x:x[1]//4<=2016)),from2017=f3(G(lambda x:x[1]//4>2016)),net_of_last_quarter=f3(z))
res['M2']=o
json.dump(res,open(R+'results/cycle3.json','w'),indent=1,default=str)
with open(R+'results/cycle3_rows.csv','w') as w:
    c=csv.writer(w); c.writerow(['family','ticker','period','signal','event_or_available','raw_return','excess_return']); c.writerows(out)
for k,v in res.items(): print(k,json.dumps(v,default=str))
