import urllib.request, io, os, json, datetime as dt, numpy as np, polars as pl, pickle
F='data/eia_cushing_to2022.csv'
if not os.path.exists(F):
    import xlrd
    b=xlrd.open_workbook(file_contents=urllib.request.urlopen('https://www.eia.gov/dnav/pet/hist_xls/W_EPC0_SAX_YCUOK_MBBLw.xls',timeout=60).read()); s=b.sheet_by_name('Data 1'); R=[]
    for r in range(3,s.nrows):
        a,v=s.cell_value(r,0),s.cell_value(r,1)
        if a and v!='' and a<=44926: R.append((dt.date(1899,12,30)+dt.timedelta(int(a)),float(v)))
    del b,s; pl.DataFrame(R,schema=['week_ending','thousand_barrels'],orient='row').write_csv(F)
w=pl.read_csv(F,try_parse_dates=True); W=w['week_ending'].to_list(); V=w['thousand_barrels'].to_numpy(); assert W[-1]<=dt.date(2022,12,31)
O='/home/claude/work/dolt/'; day,use,_=pickle.load(open(O+'meta.pkl','rb')); z=np.load(O+'adj.npz'); T=['PAA','OKE','EPD','ET','ENB']; J=[use.index(t) for t in T]; C=z['C'][:,J]; raw=z['Cl'][:,J]; ix={d:i for i,d in enumerate(day)}; G=z['G'][:,J].copy(); a=ix[dt.date(2020,3,9)]; G[a:,3]*=G[a-1,3]/G[a,3]; a=ix[dt.date(2014,8,21)]; G[a,2]=G[a-1,2]; C=raw*G; print('price days per stock',np.isfinite(C).sum(0),'of',len(day),'biggest daily move',[round(float(np.nanmax(np.abs(np.diff(np.log(C[:,k][np.isfinite(C[:,k])]))))),2) for k in range(5)])
def nth(y,m,k,n): d=dt.date(y,m,1); d+=dt.timedelta((k-d.weekday())%7); return d+dt.timedelta(7*(n-1))
H=set()
for y in range(2011,2024):
    fx=[dt.date(y,1,1),dt.date(y,7,4),dt.date(y,11,11),dt.date(y,12,25)]+([dt.date(y,6,19)] if y>=2021 else []); H|={d+dt.timedelta({5:-1,6:1}.get(d.weekday(),0)) for d in fx}; last=dt.date(y,5,31); H|={nth(y,1,0,3),nth(y,2,0,3),last-dt.timedelta(last.weekday()),nth(y,9,0,1),nth(y,10,0,2),nth(y,11,3,4)}
P=[]
for k in range(1,len(W)):
    if (W[k]-W[k-1]).days!=7 or W[k]<dt.date(2011,6,1): continue
    m=W[k]+dt.timedelta(3); r=m+dt.timedelta(3 if any(m+dt.timedelta(a) in H for a in range(3)) else 2)
    while r not in ix and r<=day[-1]: r+=dt.timedelta(1)
    if r in ix: P.append((ix[r],np.sign(V[k]-V[k-1]),W[k]))
I=np.array([p[0] for p in P]); S=np.array([p[1] for p in P]); f=C.copy()
for i in range(1,len(f)): b=~np.isfinite(f[i]); f[i][b]=f[i-1][b]
def rets(a,b): return f[b]/f[a]-1
def run(a,b,s,cost=.0005):
    r=np.nanmean(rets(a,b),1); g=s*r; t=np.abs(np.diff(s,prepend=0)); return g,g-cost*t,r
def summ(a,b,s,seed=5,n=5000):
    g,net,r=run(a,b,s); rng=np.random.default_rng(seed); nu=np.array([run(a,b,rng.permutation(s))[1].mean() for _ in range(n)]); q=np.sort(net)[::-1]; m=max(1,int(np.ceil(len(q)*.01))); sh=net.mean()/net.std()*np.sqrt(52)
    return dict(weeks=len(s),long_share=round(float((s>0).mean()),3),gross_week=round(float(g.mean()),5),net_week=round(float(net.mean()),5),net_year=round(float(net.mean()*52),4),hold_year=round(float(r.mean()*52),4),p=round(float((1+(nu>=net.mean()).sum())/(n+1)),4),win=round(float((net>0).mean()),3),sharpe=round(float(sh),2),net_year_without_best1pct=round(float(q[m:].mean()*52),4),total=round(float(np.prod(1+net)-1),3),hold_total=round(float(np.prod(1+r)-1),3))
a,b,s=I[:-1],I[1:],S[:-1]; out={}; out['main_after_publication']=summ(a,b,s); Y=np.array([day[i].year for i in a])
for nm,q in (('2011-2016',Y<=2016),('2017-2022',Y>=2017),('2011-2014_not_in_video',Y<=2014),('2015-2022_also_in_video',Y>=2015),('without_feb_to_jun_2020',~np.array([dt.date(2020,2,1)<=day[i]<=dt.date(2020,6,30) for i in a]))): out[nm]=summ(a[q],b[q],s[q])
out['video_version_week_before_publication']=summ(I[:-1],I[1:],S[1:]); out['bought_1_day_before_publication_held_a_week']=summ(I[:-1]-1,I[1:]-1,S[:-1])
g=S*np.nanmean(rets(I-1,I),1); out['publication_day_only']=dict(mean=round(float(g.mean()),5),t=round(float(g.mean()/g.std()*len(g)**.5),2))
wk=np.array([ix.get(p[2]) if p[2] in ix else -1 for p in P]); ok=wk>5; g=S[ok]*np.nanmean(rets(wk[ok]-5,wk[ok]),1); out['same_week_the_oil_was_counted']=dict(mean_week=round(float(g.mean()),5),t=round(float(g.mean()/g.std()*len(g)**.5),2))
g=S[ok]*np.nanmean(rets(wk[ok],I[ok]),1); out['friday_to_publication']=dict(mean=round(float(g.mean()),5),t=round(float(g.mean()/g.std()*len(g)**.5),2))
e=f; out['each_stock_after_publication']={}
for k,t in enumerate(T):
    r=rets(a,b)[:,k]; n=s*r-.0005*np.abs(np.diff(s,prepend=0)); rng=np.random.default_rng(1); nu=[(lambda q:(q*r-.0005*np.abs(np.diff(q,prepend=0))).mean())(rng.permutation(s)) for _ in range(2000)]; r2=rets(I[:-1],I[1:])[:,k]; n2=S[1:]*r2; nu2=[(rng.permutation(S[1:])*r2).mean() for _ in range(2000)]; out['each_stock_after_publication'][t]=dict(beats_random_pct=round(100*float((np.array(nu)<n.mean()).mean())),video_version_beats_random_pct=round(100*float((np.array(nu2)<n2.mean()).mean())))
json.dump(out,open('results/cycle10.json','w'),indent=1)
for k,v in out.items(): print(k,v)
