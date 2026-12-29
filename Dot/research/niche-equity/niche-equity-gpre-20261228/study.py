from pathlib import Path
from decimal import Decimal as D
from datetime import date, datetime
import re, json, statistics, hashlib, math
from collections import defaultdict
base = 'https://investor.gpreinc.com/news/news-details/'
# Reported current and comparative prior-year margins, same issue; all correspond to original values in annual quarters.
targets = {
'2020Q1': ('2020-05-04', '-0.01','-0.08', base+'2020/Green-Plains-Reports-First-Quarter-2020-Financial-Results/default.aspx'),
'2020Q2': ('2020-08-03', '0.09','-0.09', base+'2020/Green-Plains-Reports-Second-Quarter-2020-Financial-Results/default.aspx'),
'2020Q3': ('2020-11-04', '0.08','-0.06', base+'2020/Green-Plains-Reports-Third-Quarter-2020-Financial-Results/default.aspx'),
'2020Q4': ('2021-02-09', '0.06','0.02', 'https://www.sec.gov/Archives/edgar/data/1309402/000117184321000879/exh_991.htm'),
'2021Q1': ('2021-05-03', '0.11','-0.01', base+'2021/Green-Plains-Reports-First-Quarter-2021-Financial-Results/default.aspx'),
'2021Q2': ('2021-08-02', '0.37','0.09', 'https://www.globenewswire.com/news-release/2021/08/02/2272730/12158/en/green-plains-reports-second-quarter-2021-financial-results.html'),
'2021Q3': ('2021-11-04', '0.01','0.08', base+'2021/Green-Plains-Reports-Third-Quarter-2021-Financial-Results/default.aspx'),
'2021Q4': ('2022-02-11', '0.20','0.06', base+'2022/Green-Plains-Reports-Fourth-Quarter-and-Full-Year-2021-Financial-Results/default.aspx'),
'2022Q1': ('2022-05-02', '-0.07','0.11', base+'2022/Green-Plains-Reports-First-Quarter-2022-Financial-Results/default.aspx'),
'2022Q2': ('2022-08-02', '0.28','0.37', base+'2022/Green-Plains-Reports-Second-Quarter-2022-Financial-Results/default.aspx')}
rows=[]; missing=[]; qdata=defaultdict(list)
for line in Path('sources.tsv').read_text().splitlines():
 ds,url=line.split('\t'); day=date.fromisoformat(ds); assert date(2020,1,1)<=day<=date(2022,6,30)
 raw=Path(ds+'.txt').read_bytes(); t=raw.decode('latin-1'); assert day==datetime.strptime(re.search(r'([A-Z][a-z]{2} \d{1,2}, \d{4})',t).group(1),'%b %d, %Y').date()
 if '#N/A' in re.search(r'Difference between.*?of co-products[^\r\n]*',t,re.S).group(0):
  missing.append(dict(date=ds, source=url, reason='missing same-week prior-year spread', sha256=hashlib.sha256(raw).hexdigest())); continue
 diff=list(map(D,re.search(r'Difference between\s+corn price & value\s+of co-products\s+\$\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)',t).groups()))
 yields=list(map(D,re.search(r'Ethanol yield per\s+bushel processed\s+gal\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)',t).groups()))
 co=list(map(D,re.search(r'Value of ethanol and\s+DDGS from bushel\s+of corn\s+\$\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)',t).groups()))
 corn=list(map(D,re.search(r'IA points\s+\$/bu\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)',t).groups()))
 assert all(abs(a-b-c)<=D('.011') for a,b,c in zip(co,corn,diff)), (ds,co,corn,diff)
 q=f'{day.year}Q{(day.month-1)//3+1}'
 # Source is date-labeled original publication, intra-day time code unverified. Use conservative date+1 before disclosure, weeks apart.
 assert day<date.fromisoformat(targets[q][0]); assert (date.fromisoformat(targets[q][0])-day).days>2
 delta=diff[0]/yields[0]-diff[2]/yields[2]
 qdata[q].append(delta)
 rows.append(dict(date=ds,source=url,sha256=hashlib.sha256(raw).hexdigest(),quarter=q,spread_now=str(diff[0]),spread_prior=str(diff[2]),yield_now=str(yields[0]),yield_prior=str(yields[2]),delta=str(delta)))
assert len(rows)+len(missing)==30 and len({r['date'][:7] for r in rows+missing})==30
out=[]
for q,arr in sorted(qdata.items()):
 if len(arr)!=3: continue
 announce,c,p,source=targets[q]
 act=D(c)-D(p); pred=sum(arr)/3
 out.append(dict(quarter=q,announcement=announce,source=source,current=c,prior=p,actual_change=float(act),predicted_change=float(pred),model_error=float(abs(pred-act)),baseline_error=float(abs(act)),direction_correct=(pred*act>0),lead_days=(date.fromisoformat(announce)-max(date.fromisoformat(r['date']) for r in rows if r['quarter']==q)).days))
metrics={}
for label,qs in [('development',[r for r in out if r['quarter']<'2022']),('exploratory_eval',[r for r in out if r['quarter']>='2022']),('all_descriptive',out)]:
 metrics[label]={'n':len(qs),'mae_model':statistics.mean(r['model_error'] for r in qs),'mae_seasonal':statistics.mean(r['baseline_error'] for r in qs),'direction_hits':sum(r['direction_correct'] for r in qs),'model_wins':sum(r['model_error']<r['baseline_error'] for r in qs)}
 n=len(qs);w=metrics[label]['model_wins'];metrics[label]['one_sided_sign_p_iid_diagnostic']=sum(math.comb(n,k) for k in range(w,n+1))/2**n
Path('results.json').write_text(json.dumps({'monthly':rows,'missing':missing,'quarters':out,'metrics':metrics},indent=2))
print(json.dumps({'quarters':out,'metrics':metrics},indent=2))
