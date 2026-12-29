from pathlib import Path
from datetime import date,datetime
import re,json,statistics,math,hashlib
from collections import defaultdict
from decimal import Decimal as D
sources=json.loads(Path('sources.json').read_text());assert len(sources)==27
month={};qr=defaultdict(list)
for r in sources:
 raw=Path(r['date']+'.txt').read_bytes(); assert hashlib.sha256(raw).hexdigest()==r['sha256'];t=raw.decode('latin-1');p=date.fromisoformat(r['date']);ad=datetime.strptime(re.search(r'Released ([A-Za-z]+ \d{1,2}, \d{4})',t).group(1),'%B %d, %Y').date(); assert ad==p
 y=p.year;m=p.month-1;assert 1<=m<=9 and 2020<=y<=2022
 first=re.search(r'^Total red meat\s+\.+:\s+(\S+)\s+(\S+)\s+(\S+)',t,re.M);assert first
 value=D(first.group(3).replace(',',''));assert D(2500)<value<D(6000)
 k=f'{y}-{m:02d}';month[k]=dict(month=k,release_date=r['date'],millions_lb=str(value),url=r['url'],sha256=r['sha256']);qr[(y,(m-1)//3+1)].append((value,p))
assert len(month)==27; assert all(len(a)==3 for a in qr.values())
root='https://www.sec.gov/Archives/edgar/data/916540/'
targets={
 (2021,1):(-0.5,'2021-05-11','000091654021000017/dar-20210403.htm','000091654021000016/0000916540-21-000016-index.htm'),
 (2021,2):(1.7,'2021-08-10','000091654021000028/dar-20210703.htm','000091654021000027/exh991-pressreleaseq22021.htm'),
 (2021,3):(1.9,'2021-11-09','000091654021000034/dar-20211002.htm','000091654021000033/0000916540-21-000033-index.htm'),
 (2022,1):(3.6,'2022-05-10','000091654022000016/dar-20220402.htm','000091654022000015/0000916540-22-000015-index.htm'),
 (2022,2):(23.3,'2022-08-09','000091654022000024/dar-20220702.htm','000091654022000023/0000916540-22-000023-index.htm'),
 (2022,3):(39.6,'2022-11-08','000091654022000034/dar-20221001.htm','000091654022000033/0000916540-22-000033-index.htm')}
rows=[]
for (y,k),(actual,ann,fil,pr) in targets.items():
 cur,old=qr[y,k],qr[y-1,k];v=sum(a[0] for a in cur);w=sum(a[0] for a in old);pred=float((v/w-1)*100);lead=(date.fromisoformat(ann)-max(a[1] for a in cur)).days;assert lead>1
 rows.append(dict(quarter=f'{y}Q{k}',current_million_lb=str(v),prior_million_lb=str(w),predicted_pct=pred,actual_pct=actual,model_abs_error_pp=abs(actual-pred),seasonal_error_pp=abs(actual),direction_correct=pred*actual>0,lead_days=lead,issuer_result_date=ann,filing=root+fil,press_release=root+pr))
metrics={}
for tag,rs in [('dev',rows[:3]),('eval',rows[3:]),('all',rows)]:
 n=len(rs);wins=sum(r['model_abs_error_pp']<r['seasonal_error_pp'] for r in rs)
 metrics[tag]=dict(n=n,model_mae_pp=statistics.mean(r['model_abs_error_pp'] for r in rs),seasonal_mae_pp=statistics.mean(r['seasonal_error_pp'] for r in rs),dir_correct=sum(r['direction_correct'] for r in rs),model_wins=wins,iid_sign_p_diagnostic=sum(math.comb(n,k) for k in range(wins,n+1))/2**n)
Path('results.json').write_text(json.dumps(dict(months=month,rows=rows,metrics=metrics),indent=2));print(json.dumps(dict(rows=rows,metrics=metrics),indent=2))
