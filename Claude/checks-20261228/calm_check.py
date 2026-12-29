import csv,statistics as st,datetime as dt,json,polars as pl
R=list(csv.DictReader(open('/mnt/user-data/uploads/9337c7e2-CALM_Cycle11_reconstruction.csv'))); f=lambda r,k:float(r[k]); bad=[]
for r in R:
    c=f(r,'prior_year_dozens_m')*(1-f(r,'prior_year_specialty_pct')/100); p=f(r,'prior_year_sales_usd_m'); w=p+(f(r,'wasde_forecast_cents_per_dozen')-f(r,'wasde_prior_forecast_cents_per_dozen'))/100*c; e=p+(f(r,'nass_usd_per_dozen')-f(r,'nass_yr_ago_usd_per_dozen'))*c; a=f(r,'actual_sales_as_first_reported_usd_m')
    for k,v in (('estimated_conventional_dozens_m',c),('wasde_proxy_sales_usd_m',w),('e1_reconstructed_sales_usd_m',e),('actual_less_proxy_usd_m',a-w),('e1_less_proxy_usd_m',e-w),('wasde_abs_error_usd_m',abs(a-w)),('e1_abs_error_usd_m',abs(a-e))):
        if abs(v-f(r,k))>5e-4: bad.append((r['wasde_issue'],k,v,r[k]))
    assert r['previous_report_date']<r['wasde_issue']<r['nass_issue']<r['calm_results_date']<='2022-12-31'
print('rows',len(R),'arithmetic mismatches',bad); m=lambda k,S:round(st.mean(f(r,k) for r in S),2)
for n,S in (('all',R),('2019-21',[r for r in R if r['wasde_issue']<'2022']),('2022',[r for r in R if r['wasde_issue']>='2022'])): print(n,len(S),'WASDE MAE',m('wasde_abs_error_usd_m',S),'E1 MAE',m('e1_abs_error_usd_m',S),'E1 wins',sum(f(r,'e1_abs_error_usd_m')<f(r,'wasde_abs_error_usd_m') for r in S),'direction right',sum(f(r,'actual_less_proxy_usd_m')*f(r,'e1_less_proxy_usd_m')>0 for r in S))
x=pl.read_parquet('/home/claude/sec/fin.parquet').filter(pl.col('cik')==16160).sort('filed'); print(x.columns); X=[(a,b,c) for a,b,c in x.select('period','filed','rev').iter_rows() if c]; print(len(X),X[-3:])
ok=0
for r in R:
    d=dt.date.fromisoformat(r['calm_results_date']); a=f(r,'actual_sales_as_first_reported_usd_m'); h=[z for z in X if abs((z[1]-d).days)<=6]; ann=[z for z in h if z[2]/1e6>a*1.7]; q=[z for z in h if z not in ann]
    if q: s=round(q[0][2]/1e6,3); ok+=abs(s-a)<.01; print(r['calm_results_date'],a,'SEC data',s,'' if abs(s-a)<.01 else '<<<')
    elif ann: 
        v=[z[2]/1e6 for z in X if 60<(ann[0][0]-z[0]).days<330]; print(r['calm_results_date'],a,'SEC full year less three quarters',round(ann[0][2]/1e6-sum(v[-3:]),3)); ok+=abs(ann[0][2]/1e6-sum(v[-3:])-a)<.02
    else: print(r['calm_results_date'],a,'no match')
print('sales confirmed',ok,'of',len(R))
