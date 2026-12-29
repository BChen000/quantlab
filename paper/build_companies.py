import csv, datetime as dt, json, os, re, sys, time, urllib.error, urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('LIST_DIR', HERE)
CONTACT = os.environ.get('SEC_CONTACT', '').strip()
AGENT = f'quantlab paper test {CONTACT}'
REFRESH_AFTER, FRESH_REPORT, SMALLEST, SAME = 20, 183, 1500, 0.7
GROSS = ['GrossProfit']
SALES = ['Revenues', 'SalesRevenueNet', 'RevenueFromContractWithCustomerExcludingAssessedTax']
COSTS = ['CostOfRevenue', 'CostOfGoodsAndServicesSold', 'CostOfGoodsSold']
SKIP = {'6798', '6726', '6770', '6221'}


def get(url):
    for k in range(5):
        try:
            time.sleep(0.2)
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=90) as f:
                return json.loads(f.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 403:
                raise RuntimeError('SEC refused the request')
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass
        time.sleep(3 * (k + 1))
    raise RuntimeError('no answer from SEC')


def frame(tag, period):
    d = get(f'https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{period}.json')
    return d['data'] if d else []


def pick(tags, period):
    out = {}
    for t in tags:
        for r in frame(t, period):
            out.setdefault((r['cik'], r['end']), r['val'])
    return out


def build(today):
    y, q = today.year, (today.month - 1) // 3 + 1
    quarters = []
    for _ in range(4):
        quarters.append(f'CY{y}Q{q}')
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    oldest = str(today - dt.timedelta(FRESH_REPORT))
    reports, assets = {}, {}
    for p in quarters + [f'CY{today.year - 1}', f'CY{today.year}']:
        g, v, c = pick(GROSS, p), pick(SALES, p), pick(COSTS, p)
        k = 4 if 'Q' in p else 1
        for z in set(g) | (set(v) & set(c)):
            reports.setdefault(z[0], []).append((z[1], k, g[z] if z in g else v[z] - c[z]))
    for p in quarters:
        for r in frame('Assets', p + 'I'):
            assets[(r['cik'], r['end'])] = r['val']
    listed = {}
    for c, name, ticker, market in get('https://www.sec.gov/files/company_tickers_exchange.json')['data']:
        if market in ('Nasdaq', 'NYSE') and ticker and (('-' not in ticker) or re.fullmatch(r'[A-Z]+-[AB]', ticker)):
            listed.setdefault(c, (ticker, name))
    f = os.path.join(OUT, 'industry_codes.json')
    codes = json.load(open(f)) if os.path.exists(f) else {}
    rows, why = [], Counter()
    for c, x in sorted(reports.items()):
        x = [r for r in x if oldest <= r[0] <= str(today) and assets.get((c, r[0]), 0) > 0]
        if not x or c not in listed:
            continue
        end, k, v = max(x, key=lambda r: (r[0], -r[1]))
        if str(c) not in codes:
            s = get(f'https://data.sec.gov/submissions/CIK{c:010d}.json')
            why['new companies looked up'] += 1
            codes[str(c)] = [s.get('sic') or '', bool({'10-K', '10-Q'} & set(s['filings']['recent']['form'][:60]))] if s else ['', False]
        sic, domestic = codes[str(c)]
        if not sic.isdigit() or sic in SKIP or not domestic:
            why['left out'] += 1
            continue
        ticker, name = listed[c]
        rows.append([ticker.replace('-', '.'), c, name.replace(',', ''), int(sic) // 100, round(v * k / assets[(c, end)], 5), end, 'year' if k == 1 else 'quarter'])
    return sorted(rows), codes, dict(why)


def main():
    today = dt.date.fromisoformat(os.environ.get('LIST_DAY') or str(dt.date.today()))
    f, g = os.path.join(OUT, 'companies.csv'), os.path.join(OUT, 'companies_date.txt')
    age = (today - dt.date.fromisoformat(open(g).read().strip())).days if os.path.exists(g) else 999
    if age < REFRESH_AFTER and '--force' not in sys.argv:
        print(f'Company list is {age} days old. No refresh needed.')
        return
    if '@' not in CONTACT:
        print(f'Company list is {age} days old. Add SEC_CONTACT (an email address) so SEC allows the refresh.')
        return
    rows, codes, why = build(today)
    old = {r['ticker'] for r in csv.DictReader(open(f))} if os.path.exists(f) else set()
    same = len(old & {r[0] for r in rows}) / len(old) if old else 1
    print(len(rows), 'companies,', f'{same:.0%} of the old list still there,', why)
    if len(rows) < SMALLEST or same < SAME:
        sys.exit('The new list looks incomplete, so the old one stays.')
    with open(f + '.tmp', 'w', newline='') as h:
        w = csv.writer(h, lineterminator='\n')
        w.writerow(['ticker', 'cik', 'name', 'group', 'gp_to_assets', 'period_end', 'report'])
        w.writerows(rows)
    os.replace(f + '.tmp', f)
    json.dump(codes, open(os.path.join(OUT, 'industry_codes.json'), 'w'), sort_keys=True, separators=(',', ':'))
    open(g, 'w').write(f'{today}\n')


if __name__ == '__main__':
    main()
