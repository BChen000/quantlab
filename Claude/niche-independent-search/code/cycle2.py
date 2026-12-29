import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, datetime as dt, json, csv, engine as e
R='/home/claude/work/ind/'
def loadrev(f):
    out={}
    for l in open(R+f):
        p=l.split(); d={}; assert sum(int(x.split(':')[1]) for x in p[2:])==int(p[1]),p[0]
        for x in p[2:]:
            a,v=x.split(':'); D=dt.date(2000+int(a[:2]),int(a[2:4]),int(a[4:]))
            for i in (e.qidx(D)-1,e.qidx(D)):
                if abs((e.qend(i)-D).days)<=10: d.setdefault(i,int(v))
        out[p[0]]=d
    return out
rev={**loadrev('data/revenue_c1.txt'),**loadrev('data/revenue_c2.txt')}
yoy=lambda t,q:np.log(rev[t][q]/rev[t][q-4]) if rev[t].get(q,0)>0 and rev[t].get(q-4,0)>0 else None
def dg(t,q):
    a,b=yoy(t,q),yoy(t,q-1); return None if a is None or b is None else a-b
px=e.prices(['PLOW','CMP','CSV','TNDM','IIIN','UFI','CULP']); bk=e.basket(); fam={}
def add(f,t,q,s,avail,biz):
    w=e.window(px[t],bk,avail,30); fam.setdefault(f,[]).append(dict(t=t,q=q,s=s,avail=avail,r=w[2] if w else None,ex=w[3] if w else None,entry=w[0] if w else None,exit=w[1] if w else None,biz=biz))
sn={}
for l in open(R+'data/snow.txt'):
    p=l.split(); v=p[1:-1]; assert len(v)==42 and sum(sum(map(int,x.split('/'))) for x in v)==int(p[-1][4:]),p[0]
    for i,x in enumerate(v):
        a,n=map(int,x.split('/')); y=2002+i//2; sn[(p[0],y*4+(0 if i%2==0 else 3))]=(a/10,n)
st=sorted({k[0] for k in sn}); ok=lambda s,q:(s,q) in sn and sn[(s,q)][1]>=.85*(90 if q%4==0 else 92); used={}
for y in range(2003,2023):
    for q in (y*4,y*4+3):
        u=[s for s in st if ok(s,q) and ok(s,q-4)]; used[q]=len(u)
        if len(u)<5: continue
        s=float(np.log((sum(sn[(k,q)][0] for k in u)+10)/(sum(sn[(k,q-4)][0] for k in u)+10)))
        for t in ('PLOW','CMP'): add('D',t,q,s,e.qend(q)+dt.timedelta(1),yoy(t,q))
de={}
for l in open(R+'data/deaths.txt'):
    p=l.split(); de[p[0]]={(2000+int(x[:2]))*4+int(x[3])-1:int(x.split(':')[1]) for x in p[1:]}
def dy(q):
    k='A' if q<=2016*4+2 else 'B'
    return np.log(de[k][q]/de[k][q-4]) if q in de[k] and q-4 in de[k] else None
for q in range(2003*4+1,2022*4+4):
    a,b=dy(q),dy(q-1)
    if a is not None and b is not None: add('E','CSV',q,float(a-b),e.qend(q),dg('CSV',q))
c1={}
for l in open(R+'data/raw_counts.txt'):
    p=l.split()
    if p[0]=='MINIMED':
        for x in p[1:-1]:
            y,v=x.split(':')
            for i,c in enumerate(v.split(',')): c1[int(y)*12+i]=int(c)
c={q:sum(c1.get(q*3+j-1,0) for j in range(3)) for q in range(2007*4+1,2022*4+4)}
g=lambda q:np.log((c[q]+5)/(c[q-4]+5))
for q in range(2008*4+2,2022*4+4): add('H','TNDM',q,float(g(q)-g(q-1)),e.qend(q),dg('TNDM',q))
res={}
for f,rows in fam.items():
    rr=[x for x in rows if x['ex'] is not None]; bb=[x for x in rows if x['biz'] is not None]; G={};B={}
    for x in rr: G.setdefault(x['t'],[]).append((x['s'],x['ex']))
    for x in bb: B.setdefault(x['t'],[]).append((x['s'],x['biz']))
    res[f]=dict(ret=e.pooled(G,seed=21),halves=e.halves(rr),long_pos=e.trades(rr,1),biz=e.pooled(B,seed=22))
ev=[(r['ticker'],dt.date.fromisoformat(r['date']),r['type']) for r in csv.DictReader(open(R+'data/trade_events.csv'))]
keep=[]; last={}
for t,d,k in ev:
    w=e.window(px[t],bk,d,30); i=px[t][0].index(w[0])
    if t in last and i-last[t]<30: continue
    last[t]=i; keep.append((t,d,k,w))
T=np.mean([w[3] for *_,w in keep]); rng=np.random.default_rng(23); pool={}
for t in ('IIIN','UFI','CULP'):
    D=[d for d in px[t][0] if dt.date(2003,7,1)<=d<=dt.date(2022,10,31)]; pool[t]=np.array([w[3] for w in (e.window(px[t],bk,d,30) for d in D) if w])
nk={t:sum(k[0]==t for k in keep) for t in pool}
sim=np.array([np.concatenate([rng.choice(pool[t],nk[t],replace=False) for t in pool]).mean() for _ in range(10000)])
x=np.array([w[3] for *_,w in keep])
res['G']=dict(ret=dict(n=len(keep),per=nk,mean_excess=round(float(T),4),base=round(float(sim.mean()),4),p_pos=float((1+(sim>=T).sum())/10001),p_two=float((1+(abs(sim-sim.mean())>=abs(T-sim.mean())).sum())/10001)),
  long_pos=dict(n=len(x),mean_net_excess=round(float(x.mean()-.01),4),t=round(float((x.mean()-.01)/(x.std(ddof=1)/np.sqrt(len(x)))),2),hit=float((x-.01>0).mean()),top_share=round(float((x.max()-.01)/((x-.01).sum())),3)),
  by_type={k:round(float(np.mean([w[3] for *_,kk,w in keep if kk==k])),4) for k in ('initiation','prelim')},events=[(t,str(d),k,round(float(w[3]),4)) for t,d,k,w in keep])
json.dump(res,open(R+'results/cycle2.json','w'),indent=1,default=str)
with open(R+'results/cycle2_rows.csv','w') as w:
    o=csv.writer(w); o.writerow(['family','ticker','period','signal','available','entry','exit','raw_return','excess_return','revenue_measure'])
    for f,rows in fam.items():
        for x in rows: o.writerow([f,x['t'],x['q'],round(x['s'],5),x['avail'],x['entry'],x['exit'],x['r'],x['ex'],x['biz']])
    for t,d,k,q in keep: o.writerow(['G',t,k,1,d,q[0],q[1],q[2],q[3],None])
for f,o in res.items(): print(f,json.dumps(o,default=str))
print('stations used',sorted(set(used.values())))
