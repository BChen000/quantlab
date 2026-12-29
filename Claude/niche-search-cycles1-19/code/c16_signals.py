import sys; sys.path.insert(0,'code'); import numpy as np, polars as pl, glob, gzip, zipfile, datetime as dt, io, os
import c7_run as R
from c8_ranksrc import big
S='/home/claude/sec/'; n,m=R.n,R.m; day=R.day; q0=np.load(R.O+'sig13.npz'); F=q0['F']; FD=np.array([day[int(i)] for i in F],dtype='datetime64[D]')
x=pl.concat([pl.read_parquet(f) for f in sorted(glob.glob(S+'x16_*.parquet'))]); p=x.with_columns((pl.col('tag')+'_'+pl.col('q').cast(pl.String)+'_'+pl.col('prev').cast(pl.String)).alias('c')).pivot(on='c',index=['adsh','cik','form','period','filed'],values='v',aggregate_function='first').with_columns(pl.col('period').str.to_date('%Y%m%d',strict=False),pl.col('filed').str.to_date('%Y%m%d',strict=False)).sort('cik','period','filed').unique(['cik','period','form'],keep='first').sort('cik','period'); print(p.shape,p['filed'].max()); g={}
for r in p.iter_rows(named=True): g.setdefault(r['cik'],[]).append(r)
X={k:[] for k in range(1,13)}
def first(r,ks):
    for k in ks:
        v=r.get(k)
        if v is not None: return v
    return None
for c,L in g.items():
    for i,r in enumerate(L):
        A=r.get('Assets_0_0'); d=r['filed']
        if not A or A<=0 or d is None: continue
        Q='4' if r['form']=='10-K' else '1'; ann=4 if Q=='1' else 1
        rv=[first(r,[f'{t}_{Q}_{w}' for t in ('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax')]) for w in (0,1)]; gp=[]
        for w in (0,1):
            v=r.get(f'GrossProfit_{Q}_{w}'); cc=first(r,[f'{t}_{Q}_{w}' for t in ('CostOfRevenue','CostOfGoodsAndServicesSold','CostOfGoodsSold')]); gp.append(v if v is not None else (rv[w]-cc if rv[w] is not None and cc is not None else None))
        if gp[0] is not None: X[4].append((c,d,gp[0]*ann/A))
        if None not in (*gp,*rv) and rv[0]>0 and rv[1]>0: X[9].append((c,d,gp[0]/rv[0]-gp[1]/rv[1]))
        t=[r.get(f'IncomeTaxExpenseBenefit_{Q}_{w}') for w in (0,1)]
        if None not in t: X[6].append((c,d,(t[0]-t[1])*ann/A))
        t=[r.get(f'PaymentsToAcquirePropertyPlantAndEquipment_{Q}_{w}') for w in (0,1)]
        if None not in t: X[7].append((c,d,-(t[0]-t[1])*ann/A))
        t=[r.get(f'SellingGeneralAndAdministrativeExpense_{Q}_{w}') for w in (0,1)]
        if None not in t and None not in rv and min(t[1],rv[1],t[0],rv[0])>0: X[8].append((c,d,-(np.log(t[0]/t[1])-np.log(rv[0]/rv[1]))))
        ca=r.get('CashAndCashEquivalentsAtCarryingValue_0_0'); li=r.get('Liabilities_0_0'); eq=first(r,['StockholdersEquity_0_0','StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest_0_0']); li=li if li is not None else (A-eq if eq is not None else None); ld=first(r,['LongTermDebtNoncurrent_0_0','LongTermDebt_0_0'])
        if ca is not None and li is not None: X[10].append((c,d,-((A-ca)-(li-(ld or 0)))/A))
        y=next((z for z in L[max(0,i-6):i] if 350<=(r['period']-z['period']).days<=380 and z['filed'] and z['filed']<d),None)
        if y is None: continue
        B=y.get('Assets_0_0')
        if B and B>0:
            X[1].append((c,d,-np.log(A/B)))
            for k,ks in ((2,['InventoryNet_0_0']),(3,['AccountsReceivableNetCurrent_0_0'])):
                u,v=first(r,ks),first(y,ks)
                if u is not None and v is not None: X[k].append((c,d,-(u-v)/B))
            for t in ('LongTermDebtNoncurrent_0_0','LongTermDebt_0_0'):
                u,v=r.get(t),y.get(t)
                if u is not None and v is not None: X[5].append((c,d,-(u-v)/B)); break
Z=np.full((13,len(F),m),np.nan,np.float32); C={}
def col(c,d):
    if (c,d) not in C: C[(c,d)]=R.tick(c,d)
    return C[(c,d)]
for k in range(1,11):
    for c,d,v in sorted(X[k],key=lambda z:z[1]):
        if d<dt.date(2011,1,1) or not np.isfinite(v): continue
        a=int(np.searchsorted(FD,np.datetime64(d),side='right')); b=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(130,'D'),side='right'))
        if b>a and (j:=col(c,d)) is not None: Z[k,a:b,j]=v
Z[11]=0
for f in sorted(glob.glob(S+'idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        w=l.split('|')
        if len(w)==5 and w[2] in('NT 10-K','NT 10-Q') and w[3]>'2011-12-01':
            d=dt.date.fromisoformat(w[3]); a=int(np.searchsorted(FD,np.datetime64(d),side='right')); b=int(np.searchsorted(FD,np.datetime64(d)+np.timedelta64(180,'D'),side='right')); j=col(int(w[0]),d)
            if j is not None: Z[11,a:b,j]=-1
Dn=R.D; QF=np.zeros((n,m),np.float32); kj=R.kj
for f in sorted(glob.glob(S+'ftd/*.zip')):
    for l in big(f).decode('latin1').replace('"','').split('\n')[1:]:
        w=l.split('|')
        if len(w)<6: continue
        j=kj.get(''.join(ch for ch in w[2].upper() if ch.isalnum()))
        if j is None or len(w[0])!=8: continue
        i=int(np.searchsorted(Dn,np.datetime64(f'{w[0][:4]}-{w[0][4:6]}-{w[0][6:]}')))
        if i<n:
            try: QF[i,j]=float(w[3])
            except ValueError: pass
V=np.load(R.O+'grid7.npz')['MV']
for a,i in enumerate(F):
    e=int(np.searchsorted(Dn,FD[a]-np.timedelta64(45,'D'),side='right'))-1
    if e>=21: v=np.nansum(V[e-20:e+1],0); s=QF[e-20:e+1].sum(0); Z[12,a]=np.where(v>0,-s/np.where(v>0,v,1),np.nan)
[print(k,len(X[k]) if k<11 else '','filled',round(float(np.isfinite(Z[k])[q0['F']*0==0].mean()),3)) for k in range(1,13)]; print('late notices',round(float((Z[11]<0).mean()),4)); np.savez(R.O+'sig16.npz',Z=Z)
