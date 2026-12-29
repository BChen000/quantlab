import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import numpy as np, datetime as dt, json, csv, engine as e
R='/home/claude/work/ind/'
cnt={}
for l in open(R+'data/raw_counts.txt'):
    p=l.split(); d={}
    for x in p[1:-1]:
        y,v=x.split(':')
        for i,c in enumerate(v.split(',')): d[int(y)*12+i]=int(c)
    cnt[p[0]]=d
rev={}
for l in open(R+'data/revenue_c1.txt'):
    p=l.split(); d={}
    for x in p[2:]:
        a,v=x.split(':'); D=dt.date(2000+int(a[:2]),int(a[2:4]),int(a[4:]))
        for i in (e.qidx(D)-1,e.qidx(D)):
            if abs((e.qend(i)-D).days)<=10: d.setdefault(i,int(v))
    rev[p[0]]=d
def dg(t,q):
    r=rev[t]
    if any(r.get(q-k,0)<=0 for k in (0,1,4,5)): return None
    return np.log(r[q]/r[q-4])-np.log(r[q-1]/r[q-5])
post={2019:['2019-05-08','2019-08-01','2019-11-07','2020-02-05'],2020:['2020-04-30','2020-08-04','2020-11-17','2021-01-29'],2021:['2021-05-10','2021-08-03','2021-11-04','2022-03-09'],2022:['2022-05-02','2022-08-02','2022-11-04']}
def fposted(q):
    y,i=divmod(q,4)
    if y in post: return dt.date.fromisoformat(post[y][i]) if i<len(post[y]) else None
    return e.qend(q)+dt.timedelta(180)
def series(keys,shift):
    m={}
    for k in keys:
        for a,v in cnt[k].items(): m[a]=m.get(a,0)+v
    lo=min(a for a,v in m.items() if v>0); hi=2022*12+11; out={}
    for q in range(lo//3,hi//3+1):
        w=[q*3+j-shift for j in range(3)]
        out[q]=sum(m.get(a,0) for a in w)
    return out,(lo+shift)//3
def accel(c,first):
    g=lambda q:np.log((c.get(q,0)+5)/(c.get(q-4,0)+5)); o={}
    for q in c:
        if q>=first+5 and sum(c.get(q-j,0) for j in range(6))>=20: o[q]=float(g(q)-g(q-1))
    return o
A={'CORT':['CORT'],'ACAD':['ACAD'],'SUPN':['SUPN1','SUPN2'],'VNDA':['VNDA1','VNDA2'],'PCRX':['PCRX']}
B=['IRMD','STAA','LMAT','TNDM','GKOS']
px=e.prices(list(A)+B+['RICK','PBT','SJT','SBR']); bk=e.basket()
fam={}
def add(f,t,q,s,avail,H,target=None,s_b=None):
    if avail is None: return
    w=e.window(px[t],bk,avail,H); b=dg(t,target) if target is not None else None
    fam.setdefault(f,[]).append(dict(t=t,q=q,s=s,sb=s if s_b is None else s_b,avail=avail,r=w[2] if w else None,ex=w[3] if w else None,entry=w[0] if w else None,exit=w[1] if w else None,biz=b))
for t,k in A.items():
    c,f=series(k,0)
    for q,s in accel(c,f).items(): add('A',t,q,s,fposted(q),30,q+1)
for t in B:
    c,f=series([t],1)
    for q,s in accel(c,f).items(): add('B',t,q,s,e.qend(q),30,q)
z={x.split(' ',1)[0]:list(map(int,x.split(' ',1)[1].split(','))) for x in open(R+'data/rick_tx.txt').read().split('\n')[:3]}
M=lambda k,q:(z[k][(q*3-2007*12)]+z[k][(q*3+1-2007*12)])
gt=lambda q:np.log((M('tot',q)+1)/(M('tot',q-4)+1)); gm=lambda q:np.log((M('mc',q)+1)/(M('mp',q)+1))
for q in range(2009*4+1,2022*4+4): add('C','RICK',q,float(gm(q)-gm(q-1)),e.qend(q),30,q,float(gt(q)-gt(q-1)))
P={}
for s,m,v in list(csv.reader(open('/home/claude/work/energy_to2022.csv')))[1:]: P[(s,int(m[:4])*12+int(m[5:])-1)]=float(v)
for m in range(2003*12+2,2022*12+11):
    r={k:float(np.log(P[(k,m)]/P[(k,m-1)])) for k in ('WTI','HH')}; y,i=divmod(m,12); av=(dt.date(y+(i==11),(i+1)%12+1,1)-dt.timedelta(1))
    for t,s in (('PBT',r['WTI']),('SJT',r['HH']),('SBR',(r['WTI']+r['HH'])/2)): add('F',t,m,s,av,20)
res={}
for f,rows in fam.items():
    rr=[x for x in rows if x['ex'] is not None]; bb=[x for x in rows if x['biz'] is not None]
    g={};h={}
    for x in rr: g.setdefault(x['t'],[]).append((x['s'],x['ex']))
    for x in bb: h.setdefault(x['t'],[]).append((x['sb'],x['biz']))
    o=dict(ret=e.pooled(g,seed=11),halves=e.halves(rr),long_pos=e.trades(rr,1))
    if f=='B': o['long_neg']=e.trades(rr,-1)
    if h: o['biz']=e.pooled(h,seed=12)
    res[f]=o; assert all(x['exit']<=dt.date(2022,12,30) for x in rr)
json.dump(res,open(R+'results/cycle1.json','w'),indent=1,default=str)
with open(R+'results/cycle1_rows.csv','w') as w:
    c=csv.writer(w); c.writerow(['family','ticker','period','signal','signal_business','available','entry','exit','raw_return','excess_return','revenue_growth_change'])
    for f,rows in fam.items():
        for x in rows: c.writerow([f,x['t'],x['q'],round(x['s'],5),round(x['sb'],5),x['avail'],x['entry'],x['exit'],x['r'],x['ex'],x['biz']])
for f,o in res.items(): print(f,json.dumps(o,default=str))
