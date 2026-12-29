"""Recheck two historical business forecasts and the supplied insider-event output.

Usage: python3 QuantLab_niche_audit.py [niche_alpha_independent_search.zip]
Uses only the Python standard library. No downloads, no brokerage activity.
The two business tests concern revenue lines, not share returns. The optional
ZIP check reads data without extracting files or running any supplied scripts.
It audits reported matched returns, not raw prices, Form 4s, or control selection.

Research notes, example filings and timing caveats:
https://chatgpt.com/space/page_c8c4eb757b0c81918f80906043fcb349
"""
import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
from io import StringIO
import json
from math import ceil, comb, sqrt
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

# Order is calendar quarter. Only reports available by Dec 31 2022 enter.
# Sales in millions of dollars from LCI earnings releases, category
# Travel trailers and fifth-wheels. Q2 2018 uses the three-month column.
# https://www.sec.gov/Archives/edgar/data/763744/000076374422000078/lcii-earningsreleaseq322qu.htm
LC_BASE = [404.957, 399.464, 338.830, 297.479]
# Quarter, public evidence date of month one, growth %, month two date,
# growth %, results date, reported sales $M. Total RV shipments, not retail sales.
# RV Industry Association monthly shipment reports, dated trade publications.
# https://www.rvia.org/reports-trends/rv-shipment-reports
# https://rv-pro.com/rvia-monthly-shipments-continue-return-to-pre-pandemic-levels/
# Use contemporary headlines when later tables differ. The original Apr 2022
# report says +11.5% despite counts implying +10.1%. No retrospective fix.
LC = [
 ('2019Q1','2019-02-25',-39.8,'2019-03-25',-15.4,'2019-05-07',316.871),
 ('2019Q2','2019-05-28',-15.2,'2019-06-25',-14.2,'2019-08-06',343.051),
 ('2019Q3','2019-08-26',-23.2,'2019-09-27',-15.0,'2019-11-05',314.056),
 ('2019Q4','2019-11-25',-10.5,'2019-12-23',-10.2,'2020-02-11',302.740),
 ('2020Q1','2020-02-25',29.2,'2020-03-25',1.9,'2020-05-05',307.108),
 ('2020Q2','2020-05-26',-82.1,'2020-06-24',-29.7,'2020-08-04',212.518),
 ('2020Q3','2020-08-25',53.5,'2020-09-25',17.3,'2020-11-02',417.050),
 ('2020Q4','2020-11-24',21.4,'2020-12-22',43.4,'2021-02-09',384.891),
 ('2021Q1','2021-02-25',39.2,'2021-03-25',30.1,'2021-05-04',503.016),
 ('2021Q2','2021-05-25',619.9,'2021-06-24',75.9,'2021-08-03',527.614),
 ('2021Q3','2021-08-25',3.5,'2021-09-27',33.8,'2021-11-02',602.429),
 ('2021Q4','2021-11-29',22.5,'2021-12-21',15.6,'2022-02-10',662.553),
 ('2022Q1','2022-02-25',16.0,'2022-03-25',11.3,'2022-05-10',953.226),
 ('2022Q2','2022-05-25',11.5,'2022-06-27',2.6,'2022-08-02',814.509),
 ('2022Q3','2022-08-25',-33.4,'2022-09-26',-36.0,'2022-11-01',493.515),
]
# Credit variable fees $M from MarketAxess quarterly results. Excludes rates
# and distribution fees. Prior-year early quarters combine US high grade and
# other credit. Total volume in $M is from each final month's volume release.
# https://investor.marketaxess.com/news/news-details/2022/MarketAxess-Announces-Monthly-Volume-Statistics-for-September-2022-10-05-2022/default.aspx
# https://investor.marketaxess.com/news/news-details/2022/MarketAxess-Reports-Third-Quarter-2022-Results-10-19-2022/default.aspx
MK_BASE = [88.535,90.147,95.418,88.358]
MK_BASE_VOLUME = 253109 + 236403
# Quarter, volume report, credit volume, indicative fee per million, results, fees.
MK = [
 ('2020Q1','2020-04-02',659747,188,'2020-04-29',123.580),
 ('2020Q2','2020-07-06',741846,192,'2020-07-22',142.185),
 ('2020Q3','2020-10-05',589151,204,'2020-10-27',119.992),
 ('2020Q4','2021-01-05',639628,195,'2021-01-27',124.690),
 ('2021Q1','2021-04-05',754461,191,'2021-04-22',144.255),
 ('2021Q2','2021-07-06',668876,184,'2021-07-21',123.487),
 ('2021Q3','2021-10-05',597046,182,'2021-10-20',108.323),
 ('2021Q4','2022-01-05',604403,180,'2022-01-26',108.940),
 ('2022Q1','2022-04-05',745811,172,'2022-04-20',128.682),
 ('2022Q2','2022-07-06',758994,165,'2022-07-20',125.802),
 ('2022Q3','2022-10-05',702356,165.6,'2022-10-19',116.309),
]

def screen(name, events, historical, last_release):
    hist = list(historical)
    vol0 = MK_BASE_VOLUME
    errors, leads = [], []
    for row in events:
        if name == 'LCII':
            q, first, g1, report, g2, results, actual = row
            assert first < report
            forecasts = [hist[-4]*(1+(g1+g2)/200),hist[-1],hist[-4]]
        else:
            q, report, vol, rate, results, actual = row
            forecasts = [hist[-1]*vol/vol0,hist[-1],hist[-4],rate*vol/1e6]
            vol0 = vol
        assert last_release < report < results <= '2022-12-31'
        last_release = results
        leads.append((date.fromisoformat(results)-date.fromisoformat(report)).days)
        hist.append(actual)
        errors.append([abs(f-actual) for f in forecasts])
        print(name,q,report,results,'actual',actual,'forecasts',*[round(v,4) for v in forecasts])
    print('Publication lead range in calendar days',min(leads),max(leads))
    print('MAE in $M, model / prior quarter / year ago / issuer guidance if present')
    for label, group in [('all',errors),('through 2021',errors[:-3]),('2022',errors[-3:])]:
        print(label, 'N',len(group), *[round(mean(a),5) for a in zip(*group)])
    if name == 'LCII':
        g = [a for a,x in zip(errors,events) if x[0][:4] not in ('2020','2021')]
        print('2019 and 2022 only',*[round(mean(a),5) for a in zip(*g)])
    pvalues = []
    for j in range(1,len(errors[0])):
        wins = sum(a[0]<a[j] for a in errors)
        n = sum(a[0]!=a[j] for a in errors)
        p = sum(comb(n,k) for k in range(wins,n+1))/2**n
        print('Model wins',wins,'of',n,'illustrative one-sided p',round(p,6))
        pvalues.append(p)
    return pvalues

def summarize(events):
    returns = [float(r['matched63']) for r in events]
    by_month = defaultdict(list)
    for r,z in zip(events,returns):
        by_month[r['entry'][:7]].append(z)
    v, bucket = [], []
    for key in sorted(by_month):
        bucket += by_month[key]
        if len(bucket) >= 3:
            v.append(mean(bucket))
            bucket = []
    mu = mean(v)
    u = [z-mu for z in v]
    var = sum(z*z for z in u)
    for lag in range(1,4):
        var += 2*(1-lag/4)*sum(x*y for x,y in zip(u[lag:],u[:-lag]))
    se = sqrt(var)/len(v)
    top = sorted(returns,reverse=True)[:ceil(0.01*len(returns))]
    print('Events',len(returns),'month groups',len(v),'unpooled tail',len(bucket))
    print(f'Event mean {mean(returns):.3%}, median {median(returns):.3%}, best 1% share {sum(top)/sum(returns):.2%}')
    for cost in [0,.01,.02]:
        print(f'Cost {cost:.0%}, mean by month {mu-cost:.3%}, Newey-West t {(mu-cost)/se:.3f}, median event {median(returns)-cost:.3%}')

def audit(path):
    print('I1, matched 63-session excess from rounded data. No fresh controls or prices.')
    with ZipFile(path) as z:
        def read(filename):
            names = [x for x in z.namelist() if x.endswith('/'+filename) or x == filename]
            if len(names)!=1 or z.getinfo(names[0]).file_size>5000000:
                raise ValueError(filename)
            return z.read(names[0]).decode('utf-8-sig')
        epoch = date(1970,1,1)
        low = set()
        for line in read('insider_I1_under2.txt').strip().split(';'):
            sym,*days = line.split(',')
            low.update((sym,str(epoch+timedelta(days=int(d)+13000))) for d in days if d)
        candidates = set()
        for line in read('insider_I1.txt').splitlines():
            if not line.strip():
                continue
            sym,*days = line.split()
            candidates.update((sym,str(epoch+timedelta(days=int(d)))) for d in days)
        data = csv.DictReader(StringIO(read('cycle5_rows.csv')))
        rows = [r for r in data if r['family']=='I1' and r['matched63']]
        valid = [r for r in rows if (r['ticker'],r['filed']) not in low]
        assert all((r['ticker'],r['filed']) in candidates and r['filed']<r['entry']<'2023-01-01' for r in valid)
        print('Candidate rows in file',len(candidates),'vs 4586 in writeup')
        print('With 63-session results',len(rows),'removed by supplied low-price list',len(rows)-len(valid))
        summarize(valid)
        print('2020 to 2022, surviving universe only')
        summarize([r for r in valid if r['entry']>='2020-01-01'])
        print('Reported by Claude, partial delisting check, cannot reproduce from this ZIP')
        print(json.loads(read('cycle5_survivor.json'))['combined_net1'])

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive',nargs='?',type=Path)
    args = cli.parse_args()
    ps = screen('LCII',LC,LC_BASE,'2019-02-07')
    ps += screen('MKTX',MK,MK_BASE,'2020-01-29')
    running = 0
    adj = [None]*len(ps)
    for i,j in enumerate(sorted(range(len(ps)),key=ps.__getitem__)):
        running = max(running,min(1,ps[j]*(len(ps)-i)))
        adj[j] = round(running,6)
    print('Within these five only, descriptive Holm p-values',adj)
    if args.archive:
        audit(args.archive)

