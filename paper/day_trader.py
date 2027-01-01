import datetime as dt, json, math, os, re, statistics as st, subprocess, sys, time, urllib.request
from collections import defaultdict

import gp_paper as g

CASH, SMALL, FULL, MAX_TRADES = 10000.0, 1000.0, 2000.0, 8
DAY_LOSS, FLAT_BEFORE, ENTRY_LIMIT = 0.04, 10, 120
STOP, TARGET = (1.0, 10.0), (1.0, 30.0)
DAY_FORMS = g.FORMS | {'4', '6-K', 'SC 13D', 'SCHEDULE 13D'}
ENOUGH, SCAN_SIZE, DELAY = 30, 40, 16
CAP, FRESH, LAST_ENTRY, QUICK = 0.01, 120, 14, 10
FIRST_DAY, WATCHDOG_BEFORE, EXTRA_COST = '2026-12-28', 5, 0.5
DONE = ('filled', 'canceled', 'expired', 'rejected', 'done_for_day', 'replaced')


def load(name, default):
    return g.load('day/' + name, default)


def save(name, x):
    g.save('day/' + name, x)


def clock():
    c = g.must(g.req('GET', g.TRADE + '/clock'), 'market clock')
    now, zone = dt.datetime.fromisoformat(c['timestamp'][:19]), c['timestamp'][19:].lstrip('.0123456789')
    return c['is_open'], now, dt.datetime.fromisoformat(c['next_close'][:19]), zone, utc(now, zone)


def utc(t, zone):
    return (dt.datetime.fromisoformat(t.strftime('%Y-%m-%dT%H:%M:%S') + (zone if zone != 'Z' else '+00:00'))).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def minutes(symbols, start, end):
    out, symbols = defaultdict(list), sorted(symbols)
    for a in range(0, len(symbols), 150):
        page = None
        while True:
            p = dict(symbols=','.join(symbols[a:a + 150]), timeframe='1Min', start=start, end=end, limit=10000, adjustment='raw', feed='sip')
            if page:
                p['page_token'] = page
            r = g.must(g.req('GET', g.DATA + '/stocks/bars', p), 'minute prices')
            for s, b in (r.get('bars') or {}).items():
                out[s] += [(x['t'], x['o'], x['h'], x['l'], x['c'], x['v']) for x in b]
            page = r.get('next_page_token')
            if not page:
                break
    return out


def trading_cost(price, dollars, vol):
    return min(max(math.exp(1.0 * SPREAD[0] + SPREAD[1] * math.log(price) + SPREAD[2] * math.log(dollars) + SPREAD[3] * math.log(min(max(vol, 0.005), 0.2))), 0.001), 0.15)


SPREAD = json.load(open(g.path('day/spread_model.json')))['b']


def sec(url, contact):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': f'quantlab paper test {contact}'}), timeout=15) as f:
        return json.loads(f.read())


def add_filings(rows, start, end):
    contact = os.environ.get('SEC_CONTACT', '').strip()
    for x in rows:
        x['filings'] = None
    if '@' not in contact:
        print('No SEC_CONTACT, so filings were not checked.')
        return
    began, read = time.time(), 0
    try:
        ciks = {t: c for c, _, t, _ in sec('https://www.sec.gov/files/company_tickers_exchange.json', contact)['data']}
    except Exception as e:
        print('SEC did not answer:', type(e).__name__)
        return
    for x in rows:
        if x['ticker'] not in ciks or time.time() - began > 90:
            continue
        time.sleep(0.15)
        try:
            z = sec(f"https://data.sec.gov/submissions/CIK{int(ciks[x['ticker']]):010d}.json", contact)['filings']['recent']
            new = [dict(form=form, time=when[:19] + 'Z', items=items, url=f"https://www.sec.gov/Archives/edgar/data/{int(ciks[x['ticker']])}/{acc.replace('-', '')}/{doc}") for form, when, items, acc, doc in zip(z['form'], z['acceptanceDateTime'], z['items'], z['accessionNumber'], z['primaryDocument']) if start <= when[:19] + 'Z' <= end and form in DAY_FORMS]
        except Exception:
            continue
        x['filings'], read = new[:6], read + 1
    print(f"SEC filings checked for {read} of {len(rows)} stocks, {sum(bool(x['filings']) for x in rows)} have a new one")


def scan(rehearse=False):
    is_open, now, close, zone, _ = clock()
    if rehearse:
        past = g.must(g.req('GET', g.TRADE + '/calendar', dict(start=str(now.date() - dt.timedelta(8)), end=str(now.date() - dt.timedelta(1)))), 'market calendar')
        now = dt.datetime.fromisoformat(past[-1]['date'] + 'T10:12:00')
    elif not is_open:
        print('Market is closed. No scan.')
        return
    today = now.strftime('%Y-%m-%d')
    cal = g.must(g.req('GET', g.TRADE + '/calendar', dict(start=str(now.date() - dt.timedelta(60)), end=today)), 'market calendar')
    days = [x['date'] for x in cal if x['date'] < today]
    opened = dt.datetime.fromisoformat(f"{today}T{cal[-1]['open']}:00")
    closed = dt.datetime.fromisoformat(f"{days[-1]}T{cal[-2]['close']}:00")
    seen = now - dt.timedelta(minutes=DELAY)
    if seen < opened + dt.timedelta(minutes=5):
        print('Too early. Prices come 15 minutes late, so scan from 9:51.')
        return
    if not rehearse:
        leftovers(today)
    assets = {a['symbol']: a['name'] for a in g.must(g.req('GET', g.TRADE + '/assets', dict(status='active', asset_class='us_equity')), 'stock list') if a.get('tradable') and a.get('exchange') in ('NYSE', 'NASDAQ', 'AMEX') and not g.NOT_COMMON.search(a['name']) and a['symbol'].isalpha()}
    daily = g.bars(assets, days[-21], days[-1], 'split')
    taken = set(account()) | set(g.load('ai/reserved.json', {}).get('tickers', []))
    niche = {}
    for s, b in daily.items():
        if len(b) < 18 or b[-1][0] != days[-1] or s in taken:
            continue
        m = st.median(x[1] * x[2] for x in b)
        if b[-1][1] >= g.MIN_PRICE and g.MIN_DV <= m <= g.MAX_DV:
            r = [math.log(y[1] / x[1]) for x, y in zip(b, b[1:])]
            niche[s] = dict(last=b[-1][1], dollars=m, shares=st.median(x[2] for x in b), vol=st.stdev(r))
    live = minutes(niche, utc(opened, zone), utc(seen, zone))
    news, page = defaultdict(list), None
    for _ in range(60):
        p = dict(start=utc(closed, zone), limit=50, sort='desc')
        if page:
            p['page_token'] = page
        r = g.req('GET', g.NEWS, p)
        if 'error' in r:
            print('News lookup failed:', r['message'][:100])
            break
        for n in r.get('news', []):
            if len(n.get('symbols', [])) <= 3:
                for s in n['symbols']:
                    if s in niche and len(news[s]) < 5:
                        news[s].append(dict(time=n['created_at'], url=n.get('url', '')))
        page = r.get('next_page_token')
        if not page:
            break
    part, five = max((seen - opened).seconds / 60, 5) / 390, utc(opened + dt.timedelta(minutes=5), zone)
    rows = []
    for s, x in niche.items():
        b = live.get(s)
        if not b:
            continue
        first = [v for v in b if v[0] < five]
        whole = len(first) >= 3
        gap, move = b[0][1] / x['last'] - 1, b[-1][4] / x['last'] - 1
        busy = sum(v[5] for v in b) / max(x['shares'] * part, 1)
        if b[-1][4] < g.MIN_PRICE or not (news.get(s) or (busy >= 3 and abs(move) >= 0.03)):
            continue
        rows.append(dict(ticker=s, name=assets[s], price=b[-1][4], gap_pct=round(gap * 100, 1), move_pct=round(move * 100, 1), times_normal_volume=round(busy, 1), first_5min_high=max(v[2] for v in first) if whole else None, first_5min_low=min(v[3] for v in first) if whole else None, usual_dollars_a_day=round(x['dollars']), usual_daily_move_pct=round(x['vol'] * 100, 1), cost_to_buy_and_sell_pct=round(trading_cost(b[-1][4], x['dollars'], x['vol']) * 100, 2), news=news.get(s, [])))
    rows.sort(key=lambda r: -(math.log1p(r['times_normal_volume']) * (2 if r['news'] else 1) * (1 + min(abs(r['move_pct']), 20) / 20)))
    add_filings(rows[:SCAN_SIZE], utc(closed, zone), utc(now, zone))
    if rehearse:
        print('Rehearsal for', now, 'nothing saved')
        for x in rows[:12]:
            print({k: v for k, v in x.items() if k not in ('name', 'news', 'filings')}, 'news:', len(x['news']), 'filings:', [(f['form'], f['time'], f['items']) for f in x['filings'] or []])
    else:
        old, done = load('scan.json', {}), load('state.json', {}).get('days', {})
        if old.get('date') and old['date'] != today and old['date'] not in done:
            save(f"pending-{old['date']}.json", dict(scan=old, picks=load('picks.json', {})))
        save('scan.json', dict(date=today, close=cal[-1]['close'], prices_as_of=seen.strftime('%H:%M'), niche_stocks=len(niche), candidates=rows[:SCAN_SIZE]))
    print(f'{len(niche)} small stocks checked, {len(rows)} active today, {sum(bool(r["news"]) for r in rows[:SCAN_SIZE])} of the top {len(rows[:SCAN_SIZE])} have news')


def all_orders(since):
    out, after = {}, since + 'T00:00:00Z'
    while True:
        r = g.must(g.req('GET', g.TRADE + '/orders', dict(status='all', limit=500, direction='asc', nested='true', after=after)), 'order check')
        new = [o for o in r if o['id'] not in out]
        out.update({o['id']: o for o in new})
        if len(r) < 500 or not new:
            break
        after = r[-1]['submitted_at']
    legs = {z['id'] for o in out.values() for z in (o.get('legs') or [])}
    return [o for i, o in out.items() if i not in legs]


def book(day, orders=None):
    out = {}
    for o in all_orders(day) if orders is None else orders:
        c = o['client_order_id']
        if not c.startswith('DT-' + day):
            continue
        x = out.setdefault(o['symbol'], dict(bought=0.0, paid=0.0, sold=0.0, got=0.0, working=[], buying=False, time=None, guarded=False, guards=0, asked=0.0, stop=None, target=None, strategy=None, sold_time=None, exit=None))
        x['guards'] += c[14] == 'O'
        if c[14] == 'B':
            tail = c[16 + len(o['symbol']) + 1:].split('-', 2)
            if len(tail) == 3:
                x['stop'], x['target'], x['strategy'] = int(tail[0]) / 100, int(tail[1]) / 100, tail[2]
            if o['status'] not in DONE:
                x['asked'] += (float(o['qty']) - float(o.get('filled_qty') or 0)) * float(o.get('limit_price') or 0)
        for z in [o] + (o.get('legs') or []):
            q, p = float(z.get('filled_qty') or 0), float(z.get('filled_avg_price') or 0)
            side = 'bought' if z['side'] == 'buy' else 'sold'
            x[side] += q
            x['paid' if side == 'bought' else 'got'] += q * p
            if side == 'bought' and q:
                x['time'] = x['time'] or z.get('filled_at')
            if side == 'sold' and q and str(z.get('filled_at') or '') >= str(x['sold_time'] or ''):
                x['sold_time'] = z.get('filled_at')
                x['exit'] = 'bot' if c[14] != 'O' else 'target' if z is o else 'stop'
        if o['status'] not in DONE or any(z['status'] not in DONE for z in (o.get('legs') or [])):
            x['working'].append(o['id'])
            x['buying'] = x['buying'] or c[14] == 'B'
            x['guarded'] = x['guarded'] or c[14] == 'O'
    for x in out.values():
        x['open'] = round(x['bought'] - x['sold'], 6)
    return out


def account():
    return {p['symbol']: p for p in g.must(g.req('GET', g.TRADE + '/positions'), 'positions')}


def order(cid, **body):
    r = g.req('POST', g.TRADE + '/orders', body={**dict(client_order_id=cid, time_in_force='day'), **body})
    if 'error' not in r:
        return 'no' if r.get('status') == 'rejected' else 'yes'
    if r['error'] in (0, 1) or r['error'] >= 500 or 'client_order_id' in r['message']:
        for _ in range(3):
            o = g.req('GET', g.TRADE + '/orders:by_client_order_id', dict(client_order_id=cid))
            if 'error' not in o:
                return 'yes' if o['status'] not in DONE or float(o.get('filled_qty') or 0) > 0 else 'no'
            time.sleep(3)
        if r['error'] in (0, 1) or r['error'] >= 500:
            print('No answer about', cid, 'so its money stays reserved')
            return 'unknown'
    print('Order refused:', cid, r['message'][:160])
    return 'no'


def tick(p):
    return f'{p:.2f}' if p >= 1 else f'{p:.4f}'


def quote(symbols):
    r = g.req('GET', g.DATA + '/stocks/quotes/latest', dict(symbols=','.join(symbols), feed='iex'))
    out, now = {}, dt.datetime.fromisoformat(clock()[4][:19])
    for s, q in (r.get('quotes') or {}).items() if 'error' not in r else ():
        ask, bid = float(q.get('ap') or 0), float(q.get('bp') or 0)
        age = abs((now - dt.datetime.fromisoformat(str(q.get('t') or '2000-01-01T00:00:00')[:19])).total_seconds())
        if ask >= bid > 0 and ask / bid < 1.03 and age <= FRESH:
            out[s] = ask
    return out


def to_close(x, own):
    q = min(x['open'], own) if x['open'] > 0 else max(x['open'], own)
    return q if q and (q > 0) == (x['open'] > 0) else 0


def settled(day):
    return set(load('settled.json', {}).get(day, []))


def flatten(day, symbols=None):
    ok = settled(day)
    for k in range(12):
        b = {s: x for s, x in book(day).items() if (symbols is None or s in symbols) and s not in ok}
        if all(not x['open'] and not x['working'] for x in b.values()):
            return True
        own = {s: float(p['qty']) for s, p in account().items()}
        busy = [i for x in b.values() for i in x['working']]
        if k % 3 == 0:
            for i in busy:
                g.req('DELETE', g.TRADE + '/orders/' + i)
            if busy:
                time.sleep(3)
                b = {s: x for s, x in book(day).items() if s in b}
                own = {s: float(p['qty']) for s, p in account().items()}
            for s, x in b.items():
                q = 0 if x['working'] else to_close(x, own.get(s, 0))
                if q > 0:
                    order(f'DT-{day}-X-{s}-{int(time.time())}', symbol=s, qty=f'{q:g}', side='sell', type='market')
                elif q < 0:
                    order(f'DT-{day}-C-{s}-{int(time.time())}', symbol=s, qty=f'{-q:g}', side='buy', type='market')
        time.sleep(5)
    own = {s: float(p['qty']) for s, p in account().items()}
    print('NOT CLOSED:', {s: f"orders say {x['open']:g}, account has {own.get(s, 0):g}" for s, x in book(day).items() if (x['open'] or x['working']) and s not in ok})
    return False


def record(day, b, price=None, final=False):
    name = f'days/{day}.json'
    old, p = load(name, {}), load('picks.json', {})
    if p.get('date') != day:
        p = dict(strategy_choice=old.get('strategy_choice'), trades=old.get('picks', []))
    said = {t['ticker']: t for t in p.get('trades', []) if isinstance(t, dict) and t.get('ticker')}
    names, rows = {c['ticker']: c['name'] for c in load('scan.json', {}).get('candidates', [])}, []
    names.update({t['ticker']: t['name'] for t in old.get('trades', []) if t.get('name')})
    for s in [*said, *(s for s in b if s not in said)]:
        t, x = said.get(s, {}), b.get(s) or {}
        q, cost = x.get('bought', 0), x['paid'] / x['bought'] if x.get('bought') else None
        stop, target = x.get('stop') or t.get('stop_pct'), x.get('target') or t.get('target_pct')
        row = dict(ticker=s, name=names.get(s), strategy=x.get('strategy') or t.get('strategy'), entry=t.get('entry'), stop_pct=stop, target_pct=target, shares=q, bought_at=round(cost, 4) if cost else None, bought_time=x.get('time'), status='not bought')
        row.update({'for': t.get('for'), 'against': t.get('against'), 'verdict': t.get('verdict'), 'sources': t.get('sources')})
        if q:
            still = max(x['open'], 0)
            now = (price or {}).get(s, cost)
            row.update(status='open' if still else 'sold', sold_at=round(x['got'] / x['sold'], 4) if x['sold'] else None, sold_time=x['sold_time'], exit=x['exit'], price_now=round(now, 4) if still else None, dollars=round(x['got'] + still * now - x['paid'], 2), gain=round((x['got'] + still * now) / x['paid'] - 1, 5))
        elif x.get('buying') and not final:
            row['status'] = 'waiting to buy'
        rows.append(row)
    save(name, dict(date=day, final=final, updated=clock()[4], strategy_choice=p.get('strategy_choice'), picks=p.get('trades', []), trades=rows))


def note(day, b, price=None):
    try:
        record(day, b, price)
    except Exception as e:
        print('Day page not updated:', type(e).__name__)


def leftovers(today):
    since = load('flat.json', {}).get('through', FIRST_DAY)
    orders, good = all_orders(since), True
    for day in sorted({o['client_order_id'][3:13] for o in orders if o['client_order_id'].startswith('DT-')}):
        if day < today and any((x['open'] or x['working']) and s not in settled(day) for s, x in book(day, orders).items()):
            print('Closing day trades left from', day)
            good = flatten(day) and good
    if good:
        save('flat.json', dict(through=today))
    return good


def stopped():
    if os.path.exists(g.path('STOP')):
        return True
    if os.environ.get('GITHUB_ACTIONS'):
        subprocess.run(['git', 'fetch', '-q', 'origin', 'main'], capture_output=True, timeout=60)
        return subprocess.run(['git', 'cat-file', '-e', 'origin/main:paper/STOP'], capture_output=True, timeout=60).returncode == 0
    return False


def read_picks(today):
    p, s, plays = load('picks.json', {}), load('scan.json', {}), load('playbook.json', {'strategies': {}})['strategies']
    if p.get('date') != today or s.get('date') != today:
        print('No AI picks for today.')
        return []
    seen, out = {c['ticker']: c for c in s['candidates']}, []
    for t in p.get('trades', []):
        try:
            name, plan = t['ticker'], plays.get(t['strategy'])
            stop, target = float(t['stop_pct']), float(t['target_pct'])
            kind = t['entry']['type']
            level = float(t['entry']['price']) if kind == 'above' else None
            cap = float(t['entry']['max']) if t['entry'].get('max') is not None else None
            ok = (cap is None or cap >= (level or 0.01)) and name in seen and plan and plan['status'] in ('testing', 'proven') and STOP[0] <= stop <= STOP[1] and TARGET[0] <= target <= TARGET[1] and kind in ('now', 'above') and (level is None or abs(level / seen[name]['price'] - 1) < 0.15) and name not in [x['ticker'] for x in out]
        except (KeyError, TypeError, ValueError):
            ok = False
        if ok:
            out.append(dict(ticker=name, strategy=t['strategy'], stop=stop, target=target, level=level, cap=cap, size=FULL if plan['status'] == 'proven' else SMALL, price=seen[name]['price']))
        else:
            print('Pick not usable, skipped:', str(t)[:120])
    return out[:MAX_TRADES]


def trade(buy=True):
    is_open, now, close, *_ = clock()
    if not is_open:
        print('Market is closed. No orders sent.')
        return
    if buy and os.path.exists(g.path('STOP')):
        print('STOP file found. No orders sent.')
        return
    acct = g.must(g.req('GET', g.TRADE + '/account'), 'account check')
    if not str(acct.get('account_number', '')).startswith('PA'):
        sys.exit('Stopped: this is not a paper account.')
    today = now.strftime('%Y-%m-%d')
    picks = {p['ticker']: p for p in read_picks(today)}
    if not buy and all(not x['open'] and not x['working'] for x in book(today).values()):
        print('No day trades are open, nothing to watch.')
        return
    if buy and not picks:
        if load('picks.json', {}).get('date') == today:
            note(today, book(today))
        return
    if buy and not leftovers(today):
        sys.exit('Stopped: day trades from an earlier day are still open. No new trades.')
    began, flat_at, b = now, close - dt.timedelta(minutes=FLAT_BEFORE), book(today)
    cutoff = min(now.replace(hour=LAST_ENTRY, minute=0, second=0), flat_at - dt.timedelta(minutes=60))
    budget = CASH + sum(v['made'] for v in load('state.json', {}).get('days', {}).values())
    spent = sum(x['paid'] + x['asked'] for x in b.values())
    count = len(b)
    others = {o['symbol'] for o in all_orders(today) if not o['client_order_id'].startswith('DT-')} | set((g.load(g.BOOKS['ai'][0], None) or {}).get('held') or {}) | set(account()) | set(g.load('ai/reserved.json', {}).get('tickers', []))
    fresh = quote(list(picks)) if buy else {}
    for s, p in picks.items() if buy else ():
        if s in b:
            continue
        if now >= cutoff:
            print('Too late in the day for new trades.')
            break
        if count >= MAX_TRADES:
            print('Already', MAX_TRADES, 'trades today.')
            break
        if s in others:
            print(s, 'is already used by the other bot, skipped')
            continue
        at, room = (fresh[s], CAP / 2) if s in fresh else (p['price'], CAP * 2)
        if p['cap'] and at > p['cap']:
            print(s, 'is above the highest price the pick allows, skipped')
            continue
        most, top, body = p['cap'] or 1e9, at * (1 + room), {}
        if p['level'] and s in fresh and at >= p['level']:
            top = p['level'] * (1 + 2 * CAP)
            if at > top:
                print(s, 'already ran past the entry price, skipped')
                continue
            top = min(top, most)
            body = dict(type='limit', limit_price=tick(top), time_in_force='ioc')
        elif p['level']:
            top = min(p['level'] * (1 + CAP), most)
            body = dict(type='stop_limit', stop_price=tick(p['level']), limit_price=tick(top))
        else:
            top = min(top, most)
            body = dict(type='limit', limit_price=tick(top))
        q = int(p['size'] // top)
        if q < 1 or spent + q * top > budget:
            print(s, 'does not fit the money left, skipped')
            continue
        if order(f"DT-{today}-B-{s}-{round(p['stop'] * 100)}-{round(p['target'] * 100)}-{re.sub('[^a-z0-9_]', '_', p['strategy'].lower())[:40]}", symbol=s, qty=str(q), side='buy', **body) != 'no':
            spent += q * top
            count += 1
    time.sleep(4)
    limit, rounds, clean, shown = int(os.environ.get('RUN_MINUTES', '325')), 0, True, None
    while True:
        is_open, now, close, *_ = clock()
        b, rounds = book(today), rounds + 1
        if not is_open:
            clean = all(not x['open'] and not x['working'] for x in b.values())
            break
        if now >= flat_at:
            clean = flatten(today)
            break
        if (rounds % 15 == 0 and stopped()) or (rounds == 1 and os.path.exists(g.path('STOP'))):
            print('STOP file found. Selling every day trade.')
            clean = flatten(today)
            break
        mark = {s: float(p['current_price']) for s, p in account().items()}
        look = {s: (x['bought'], x['sold'], x['buying']) for s, x in b.items()}
        if look != shown or rounds % 90 == 0:
            shown = look
            note(today, b, mark)
        total = sum(x['got'] - x['paid'] + x['open'] * mark.get(s, x['paid'] / x['bought'] if x['bought'] else 0) for s, x in b.items())
        if total <= -DAY_LOSS * CASH:
            print(f'Down ${-total:,.0f} today, which is the daily limit. Selling everything.')
            clean = flatten(today)
            break
        waited = (now - began).total_seconds() / 60
        for s, x in b.items():
            p = picks.get(s)
            if x['open'] < 0:
                flatten(today, {s})
                continue
            if x['buying'] and (x['bought'] > 0 or now >= cutoff or waited > (ENTRY_LIMIT if p and p['level'] else QUICK)):
                for i in x['working']:
                    g.req('DELETE', g.TRADE + '/orders/' + i)
            stop, target = x['stop'] or (p or {}).get('stop', STOP[0]), x['target'] or (p or {}).get('target', TARGET[1])
            if x['open'] <= 0:
                continue
            cost = x['paid'] / x['bought']
            low, high = cost * (1 - stop / 100), cost * (1 + target / 100)
            at = mark.get(s, cost)
            slack = 0.01 if x['guarded'] else 0
            if at <= low * (1 - slack) or at >= high * (1 + slack):
                flatten(today, {s})
            elif not x['guarded'] and not x['buying']:
                order(f"DT-{today}-O-{s}-{x['guards']}", symbol=s, qty=f"{x['open']:g}", side='sell', type='limit', order_class='oco', take_profit=dict(limit_price=tick(high)), stop_loss=dict(stop_price=tick(low)))
        if all(not x['open'] and not x['working'] for x in b.values()) and (b or waited > 2):
            break
        if waited > limit:
            print('Handing over to the closing job.')
            break
        time.sleep(20)
    b = book(today)
    note(today, b, {s: float(p['current_price']) for s, p in account().items()})
    print('Trades today:', {s: 'open' if x['open'] else f"{x['got'] / x['paid'] - 1:+.2%}" if x['bought'] else 'not filled' for s, x in b.items()})
    if not clean:
        sys.exit('Some day trades are still open.')


def guard():
    trade(buy=False)


def finish():
    is_open, now, close, *_ = clock()
    today = now.strftime('%Y-%m-%d')
    left = (close - now).total_seconds() / 60
    if is_open and left > 75 and all(not x['open'] and not x['working'] for x in book(today).values()):
        print('No day trades are open, nothing to close.')
        return
    while is_open and left > WATCHDOG_BEFORE:
        time.sleep(min(30, (left - WATCHDOG_BEFORE) * 60 + 1))
        is_open, now, close, *_ = clock()
        left = (close - now).total_seconds() / 60
    if not is_open:
        bad = [s for s, x in book(today).items() if (x['open'] or x['working']) and s not in settled(today)]
        if bad:
            sys.exit(f'The market is closed and these day trades are still open: {bad}. They are sold first thing next morning, before any new trade.')
        print('Market is closed and every day trade is closed.')
        return
    if not flatten(today):
        sys.exit('Some day trades are still open.')
    print('All day trades closed.')


def grade():
    is_open, now, close, zone, _ = clock()
    state = load('state.json', dict(started=None, trades=[], days={}))
    jobs = [(n, load(n, {})) for n in sorted(os.listdir(g.path('day'))) if n.startswith('pending-')] + [(None, dict(scan=load('scan.json', {}), picks=load('picks.json', {})))]
    for name, job in jobs:
        s, p = job.get('scan', {}), job.get('picks', {})
        day = s.get('date')
        if not day or day in state['days'] or (day == now.strftime('%Y-%m-%d') and is_open):
            continue
        b = book(day)
        if any((x['open'] or x['working']) and k not in settled(day) for k, x in b.items()):
            print(day, 'is not fully closed, so it is not graded yet:', [k for k, x in b.items() if x['open'] or x['working']])
            continue
        b = {k: x for k, x in b.items() if not x['open']}
        model = {c['ticker']: c['cost_to_buy_and_sell_pct'] / 100 for c in s['candidates']}
        picks = {t['ticker']: t for t in p.get('trades', []) if isinstance(t, dict) and t.get('ticker')} if p.get('date') == day else {}
        first = min((x['time'] for x in b.values() if x['time']), default=None) or utc(dt.datetime.fromisoformat(day + 'T10:30:00'), zone)
        end = utc(dt.datetime.fromisoformat(f"{day}T{s.get('close', '16:00')}:00") - dt.timedelta(minutes=FLAT_BEFORE), zone)
        m = minutes([c['ticker'] for c in s['candidates']], first[:19] + 'Z', end)
        others = [m[c['ticker']][-1][4] / m[c['ticker']][0][1] - 1 - c['cost_to_buy_and_sell_pct'] / 100 for c in s['candidates'] if len(m.get(c['ticker'], [])) > 1]
        average, made = st.mean(others) if others else 0.0, 0.0
        for t, x in b.items():
            if x['bought']:
                gain, dollars = x['got'] / x['paid'] - 1, x['got'] - x['paid']
                made += dollars
                hard = gain - EXTRA_COST * model.get(t, 0.004)
                state['trades'].append(dict(date=day, ticker=t, strategy=x['strategy'] or (picks.get(t) or {}).get('strategy', 'unknown'), gain=round(gain, 5), gain_after_extra_costs=round(hard, 5), against_scan=round(hard - average, 5), dollars=round(dollars, 2)))
        state['started'] = state['started'] or day
        state['days'][day] = dict(made=round(made, 2), trades=sum(1 for x in b.values() if x['bought']), scan_average=round(average, 5))
        record(day, b, final=True)
        if name:
            os.remove(g.path('day/' + name))
    for day in state['days']:
        if load(f'days/{day}.json', {'final': True}).get('final') is False:
            record(day, book(day), final=True)
    plays = load('playbook.json', {'strategies': {}})
    for name, x in plays['strategies'].items():
        z = [t for t in state['trades'] if t['strategy'] == name]
        gain, over = [t['gain_after_extra_costs'] for t in z], [t['against_scan'] for t in z]
        x['record'] = dict(trades=len(z), average_paper_gain=round(st.mean(t['gain'] for t in z), 5) if z else None, average_gain=round(st.mean(gain), 5) if z else None, against_scan=round(st.mean(over), 5) if z else None, luck=round(st.stdev(gain) / len(z) ** 0.5, 5) if len(z) > 1 else None, wins=sum(v > 0 for v in gain))
        if len(z) >= ENOUGH:
            e = st.stdev(gain) / len(z) ** 0.5
            f = st.stdev(over) / len(z) ** 0.5
            x['status'] = 'proven' if st.mean(gain) > 2 * e and st.mean(over) > 2 * f else 'dropped' if st.mean(gain) < 0 else 'testing'
        elif len(z) >= ENOUGH // 2 and st.mean(gain) < -2 * st.stdev(gain) / len(z) ** 0.5:
            x['status'] = 'dropped'
        elif x.get('status') not in ('testing', 'dropped'):
            x['status'] = 'testing'
    save('playbook.json', plays)
    save('state.json', state)
    total = sum(v['made'] for v in state['days'].values())
    lines = '\n'.join(f"| {n} | {x['status']} | {x['record']['trades']} | " + (f"{x['record']['average_gain']:+.2%} | {x['record']['against_scan']:+.2%} |" if x['record']['trades'] else '- | - |') for n, x in plays['strategies'].items())
    recent = '\n'.join(f"| {t['date']} | {t['ticker']} | {t['strategy']} | {t['gain']:+.2%} | ${t['dollars']:+,.2f} |" for t in state['trades'][-25:][::-1])
    open(g.path('day/RESULTS.md'), 'w').write(f"""# AI day trader

Fake money only. Started {state['started'] or 'not yet'} with ${CASH:,.0f}. Every trade is sold before the close.

**Now ${CASH + total:,.2f} ({total / CASH:+.1%})** after {len(state['days'])} days and {len(state['trades'])} trades.

## Strategies

"Average gain" takes off an extra cost, half of our cost estimate, because paper trading fills orders more easily than real trading. The dollars above do not. "Against scan" compares with buying every stock the scan found that day, after costs. A strategy needs {ENOUGH} trades before it can be called proven.

| Strategy | Status | Trades | Average gain | Against scan |
|---|---|---|---|---|
{lines}

## Latest trades

| Date | Stock | Strategy | Gain | Dollars |
|---|---|---|---|---|
{recent}
""")
    print(f"Day trader: ${CASH + total:,.2f} after {len(state['days'])} days, {len(state['trades'])} trades")


if __name__ == '__main__':
    if not os.environ.get('ALPACA_KEY') or not os.environ.get('ALPACA_SECRET'):
        print('No paper keys yet. Nothing was sent.')
    else:
        {'--scan': scan, '--trade': trade, '--guard': guard, '--close': finish, '--grade': grade, '--rehearse': lambda: scan(True)}[sys.argv[1]]()
