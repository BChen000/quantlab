import datetime as dt, json, math, os, statistics as st, sys, time
from collections import defaultdict

import gp_paper as g

CASH, SMALL, FULL, MAX_TRADES = 10000.0, 1000.0, 2000.0, 8
DAY_LOSS, FLAT_BEFORE, ENTRY_LIMIT = 0.04, 10, 120
STOP, TARGET = (1.0, 10.0), (1.0, 30.0)
ENOUGH, SCAN_SIZE, DELAY = 30, 40, 16
DONE = ('filled', 'canceled', 'expired', 'rejected', 'done_for_day', 'replaced')


def load(name, default):
    return g.load('day/' + name, default)


def save(name, x):
    g.save('day/' + name, x)


def clock():
    c = g.must(g.req('GET', g.TRADE + '/clock'), 'market clock')
    return c['is_open'], dt.datetime.fromisoformat(c['timestamp'][:19]), dt.datetime.fromisoformat(c['next_close'][:19]), c['timestamp'][19:].lstrip('.0123456789')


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


def scan(rehearse=False):
    is_open, now, close, zone = clock()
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
    assets = {a['symbol']: a['name'] for a in g.must(g.req('GET', g.TRADE + '/assets', dict(status='active', asset_class='us_equity')), 'stock list') if a.get('tradable') and a.get('exchange') in ('NYSE', 'NASDAQ', 'AMEX') and not g.NOT_COMMON.search(a['name']) and a['symbol'].isalpha()}
    daily = g.bars(assets, days[-21], days[-1], 'split')
    taken = {p['symbol'] for p in g.must(g.req('GET', g.TRADE + '/positions'), 'positions')}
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
    part = max((seen - opened).seconds / 60, 5) / 390
    rows = []
    for s, x in niche.items():
        b = live.get(s)
        if not b:
            continue
        first = b[:5]
        gap, move = b[0][1] / x['last'] - 1, b[-1][4] / x['last'] - 1
        busy = sum(v[5] for v in b) / max(x['shares'] * part, 1)
        if b[-1][4] < g.MIN_PRICE or not (news.get(s) or (busy >= 3 and abs(move) >= 0.03)):
            continue
        rows.append(dict(ticker=s, name=assets[s], price=b[-1][4], gap_pct=round(gap * 100, 1), move_pct=round(move * 100, 1), times_normal_volume=round(busy, 1), first_5min_high=max(v[2] for v in first), first_5min_low=min(v[3] for v in first), usual_dollars_a_day=round(x['dollars']), usual_daily_move_pct=round(x['vol'] * 100, 1), cost_to_buy_and_sell_pct=round(trading_cost(b[-1][4], x['dollars'], x['vol']) * 100, 2), news=news.get(s, [])))
    rows.sort(key=lambda r: -(math.log1p(r['times_normal_volume']) * (2 if r['news'] else 1) * (1 + min(abs(r['move_pct']), 20) / 20)))
    if rehearse:
        print('Rehearsal for', now, 'nothing saved')
        for x in rows[:12]:
            print({k: v for k, v in x.items() if k not in ('name', 'news')}, 'news:', len(x['news']))
    else:
        save('scan.json', dict(date=today, prices_as_of=seen.strftime('%H:%M'), niche_stocks=len(niche), candidates=rows[:SCAN_SIZE]))
    print(f'{len(niche)} small stocks checked, {len(rows)} active today, {sum(bool(r["news"]) for r in rows[:SCAN_SIZE])} of the top {len(rows[:SCAN_SIZE])} have news')


def book(today):
    r = g.must(g.req('GET', g.TRADE + '/orders', dict(status='all', limit=500, direction='asc', nested='true', after=today + 'T00:00:00Z')), 'order check')
    out = {}
    for o in r:
        c = o['client_order_id']
        if not c.startswith('DT-' + today):
            continue
        x = out.setdefault(o['symbol'], dict(bought=0.0, paid=0.0, sold=0.0, got=0.0, working=[], buying=False, time=None, guarded=False))
        for z in [o] + (o.get('legs') or []):
            q, p = float(z.get('filled_qty') or 0), float(z.get('filled_avg_price') or 0)
            side = 'bought' if z['side'] == 'buy' else 'sold'
            x[side] += q
            x['paid' if side == 'bought' else 'got'] += q * p
            if side == 'bought' and q:
                x['time'] = x['time'] or z.get('filled_at')
        if o['status'] not in DONE or any(z['status'] not in DONE for z in (o.get('legs') or [])):
            x['working'].append(o['id'])
            if c[14] == 'B':
                x['buying'] = True
            if c[14] == 'O':
                x['guarded'] = True
    for x in out.values():
        x['open'] = round(x['bought'] - x['sold'], 6)
    return out


def order(cid, **body):
    r = g.req('POST', g.TRADE + '/orders', body=dict(client_order_id=cid, time_in_force='day', **{k: v for k, v in body.items()}))
    if 'error' in r and 'client_order_id' not in r['message']:
        print('Order refused:', cid, r['message'][:160])
        return False
    return True


def tick(p):
    return f'{p:.2f}' if p >= 1 else f'{p:.4f}'


def quote(symbols):
    r = g.req('GET', g.DATA + '/stocks/quotes/latest', dict(symbols=','.join(symbols), feed='iex'))
    out = {}
    for s, q in (r.get('quotes') or {}).items() if 'error' not in r else ():
        a, b = float(q.get('ap') or 0), float(q.get('bp') or 0)
        if a > 0 and b > 0 and a / b < 1.03:
            out[s] = (a + b) / 2
    return out


def flatten(today, symbols=None):
    for k in range(12):
        b = {s: x for s, x in book(today).items() if symbols is None or s in symbols}
        busy = [i for x in b.values() for i in x['working']]
        left = {s: x['open'] for s, x in b.items() if x['open'] > 0}
        if not busy and not left:
            return True
        if k % 3 == 0:
            for i in busy:
                g.req('DELETE', g.TRADE + '/orders/' + i)
            time.sleep(3)
            b = {s: x for s, x in book(today).items() if symbols is None or s in symbols}
            own = {p['symbol']: float(p['qty']) for p in g.must(g.req('GET', g.TRADE + '/positions'), 'positions')}
            for s, x in b.items():
                q = min(x['open'], own.get(s, 0))
                if q > 0 and not x['working']:
                    order(f'DT-{today}-X-{s}-{int(time.time())}', symbol=s, qty=f'{q:g}', side='sell', type='market')
        time.sleep(5)
    print('Still open after many tries:', {s: x['open'] for s, x in book(today).items() if x['open'] > 0})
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
            ok = name in seen and plan and plan['status'] in ('testing', 'proven') and STOP[0] <= stop <= STOP[1] and TARGET[0] <= target <= TARGET[1] and kind in ('now', 'above') and (level is None or abs(level / seen[name]['price'] - 1) < 0.15) and name not in [x['ticker'] for x in out]
        except (KeyError, TypeError, ValueError):
            ok = False
        if ok:
            out.append(dict(ticker=name, strategy=t['strategy'], stop=stop, target=target, level=level, size=FULL if plan['status'] == 'proven' else SMALL, price=seen[name]['price']))
        else:
            print('Pick not usable, skipped:', str(t)[:120])
    return out[:MAX_TRADES]


def trade():
    is_open, now, close, _ = clock()
    if not is_open:
        print('Market is closed. No orders sent.')
        return
    if os.path.exists(g.path('STOP')):
        print('STOP file found. No orders sent.')
        return
    acct = g.must(g.req('GET', g.TRADE + '/account'), 'account check')
    if not str(acct.get('account_number', '')).startswith('PA'):
        sys.exit('Stopped: this is not a paper account.')
    today = now.strftime('%Y-%m-%d')
    picks = {p['ticker']: p for p in read_picks(today)}
    if not picks:
        return
    began, flat_at, b = now, close - dt.timedelta(minutes=FLAT_BEFORE), book(today)
    held = {p['symbol'] for p in g.must(g.req('GET', g.TRADE + '/positions'), 'positions')}
    price = quote(list(picks))
    if now < flat_at - dt.timedelta(minutes=30):
        for s, p in picks.items():
            if s in b or s in held:
                continue
            at = price.get(s, p['price'])
            q = int(p['size'] // max(at, p['level'] or 0))
            if q < 1:
                print(s, 'costs more than the trade size, skipped')
                continue
            if p['level'] and p['level'] > at:
                order(f'DT-{today}-B-{s}', symbol=s, qty=str(q), side='buy', type='stop', stop_price=tick(p['level']))
            else:
                order(f'DT-{today}-B-{s}', symbol=s, qty=str(q), side='buy', type='market')
    time.sleep(4)
    limit = int(os.environ.get('RUN_MINUTES', '325'))
    while True:
        is_open, now, close, _ = clock()
        if not is_open:
            return
        b = book(today)
        if now >= flat_at:
            flatten(today)
            break
        mark = {p['symbol']: float(p['current_price']) for p in g.must(g.req('GET', g.TRADE + '/positions'), 'positions')}
        total = sum(x['got'] - x['paid'] + x['open'] * mark.get(s, x['paid'] / x['bought'] if x['bought'] else 0) for s, x in b.items())
        if total <= -DAY_LOSS * CASH:
            print(f'Down ${-total:,.0f} today, which is the daily limit. Selling everything.')
            flatten(today)
            break
        for s, x in b.items():
            p = picks.get(s)
            if x['buying'] and (now - began).seconds > ENTRY_LIMIT * 60:
                for i in x['working']:
                    g.req('DELETE', g.TRADE + '/orders/' + i)
                continue
            if x['open'] <= 0 or not p or x['buying']:
                continue
            cost = x['paid'] / x['bought']
            low, high = cost * (1 - p['stop'] / 100), cost * (1 + p['target'] / 100)
            at = mark.get(s, cost)
            if at <= low * 0.99 or at >= high * 1.01:
                flatten(today, {s})
            elif not x['guarded']:
                if at <= low or at >= high or not order(f"DT-{today}-O-{s}-{int(x['open'])}", symbol=s, qty=f"{x['open']:g}", side='sell', type='limit', order_class='oco', take_profit=dict(limit_price=tick(high)), stop_loss=dict(stop_price=tick(low))):
                    if at <= low or at >= high:
                        flatten(today, {s})
        if b and all(x['open'] <= 0 and not x['working'] for x in b.values()):
            break
        if (now - began).seconds > limit * 60:
            print('Handing over to the closing job.')
            break
        time.sleep(20)
    b = book(today)
    print('Trades today:', {s: f"{(x['got'] / x['sold']) / (x['paid'] / x['bought']) - 1:+.2%}" if x['sold'] and x['bought'] else 'open' if x['open'] else 'not filled' for s, x in b.items()})


def finish():
    is_open, now, close, _ = clock()
    left = (close - now).total_seconds() / 60
    if not is_open or left > 75:
        print('Nothing to close now.')
        return
    while left > FLAT_BEFORE:
        time.sleep(min(30, (left - FLAT_BEFORE) * 60 + 1))
        is_open, now, close, _ = clock()
        left = (close - now).total_seconds() / 60
        if not is_open:
            return
    print('All day trades closed.' if flatten(now.strftime('%Y-%m-%d')) else 'Some day trades are still open.')


def grade():
    is_open, now, close, zone = clock()
    state = load('state.json', dict(started=None, trades=[], days={}))
    p, s = load('picks.json', {}), load('scan.json', {})
    day = s.get('date')
    if day and day not in state['days'] and (day < now.strftime('%Y-%m-%d') or not is_open):
        b, picks = book(day), {t['ticker']: t for t in p.get('trades', []) if isinstance(t, dict) and t.get('ticker')} if p.get('date') == day else {}
        if any(x['open'] > 0 for x in b.values()):
            print('Warning, still open:', [k for k, x in b.items() if x['open'] > 0])
        first = min((x['time'] for x in b.values() if x['time']), default=None) or utc(dt.datetime.fromisoformat(day + 'T10:30:00'), zone)
        end = utc(dt.datetime.fromisoformat(day + 'T15:50:00'), zone)
        m = minutes([c['ticker'] for c in s['candidates']], first[:19] + 'Z', end)
        others = [m[c['ticker']][-1][4] / m[c['ticker']][0][1] - 1 - c['cost_to_buy_and_sell_pct'] / 100 for c in s['candidates'] if len(m.get(c['ticker'], [])) > 1]
        average = st.mean(others) if others else 0.0
        made = 0.0
        for t, x in b.items():
            if x['bought'] and x['sold']:
                gain = (x['got'] / x['sold']) / (x['paid'] / x['bought']) - 1
                made += x['got'] - x['paid'] * min(x['sold'] / x['bought'], 1)
                state['trades'].append(dict(date=day, ticker=t, strategy=(picks.get(t) or {}).get('strategy', 'unknown'), gain=round(gain, 5), against_scan=round(gain - average, 5), dollars=round(x['got'] - x['paid'], 2)))
        state['started'] = state['started'] or day
        state['days'][day] = dict(made=round(made, 2), trades=sum(1 for x in b.values() if x['bought']), scan_average=round(average, 5))
    plays = load('playbook.json', {'strategies': {}})
    for name, x in plays['strategies'].items():
        z = [t for t in state['trades'] if t['strategy'] == name]
        gain, over = [t['gain'] for t in z], [t['against_scan'] for t in z]
        x['record'] = dict(trades=len(z), average_gain=round(st.mean(gain), 5) if z else None, against_scan=round(st.mean(over), 5) if z else None, luck=round(st.stdev(gain) / len(z) ** 0.5, 5) if len(z) > 1 else None, wins=sum(v > 0 for v in gain))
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

"Against scan" compares with buying every stock the scan found that day, after costs. A strategy needs {ENOUGH} trades before it can be called proven.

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
        {'--scan': scan, '--trade': trade, '--close': finish, '--grade': grade, '--rehearse': lambda: scan(True)}[sys.argv[1]]()
