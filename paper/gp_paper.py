import csv, datetime as dt, json, os, re, statistics as st, sys, time, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict

TRADE = 'https://paper-api.alpaca.markets/v2'
DATA = 'https://data.alpaca.markets/v2'
HERE = os.path.dirname(os.path.abspath(__file__))
START_CASH, SLOTS, PER_GROUP, SESSIONS = 10000.0, 40, 4, 1
BUY_AT, KEEP_AT, MIN_GROUP = 0.8, 0.6, 5
MIN_PRICE, MIN_DV, MAX_DV = 2.0, 2e5, 2e7
MAX_LIST_AGE = 100
MAX_SELLS, BASKET_SESSIONS = 15, 21
NOT_COMMON = re.compile(r'warrant|right|unit|preferred|depositary|\bADR\b|\bADS\b|\bETF\b|\bETN\b|\bfund\b|notes? due|debenture|trust preferred', re.I)


def path(name):
    return os.path.join(HERE, name)


def req(method, url, params=None, body=None):
    if params:
        url += '?' + urllib.parse.urlencode(params)
    head = {'APCA-API-KEY-ID': os.environ['ALPACA_KEY'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_SECRET'], 'Content-Type': 'application/json'}
    for k in range(5):
        r = urllib.request.Request(url, method=method, headers=head, data=json.dumps(body).encode() if body else None)
        try:
            with urllib.request.urlopen(r, timeout=60) as f:
                t = f.read()
                return json.loads(t) if t else {}
        except urllib.error.HTTPError as e:
            t = e.read().decode('utf8', 'replace')
            if e.code == 429 or (e.code >= 500 and method == 'GET'):
                time.sleep(3 * (k + 1))
                continue
            return {'error': e.code, 'message': t[:300]}
        except (urllib.error.URLError, TimeoutError) as e:
            if method != 'GET':
                return {'error': 0, 'message': str(e)}
            time.sleep(3 * (k + 1))
    return {'error': 1, 'message': 'no answer after 5 tries'}


def must(x, what):
    if isinstance(x, dict) and 'error' in x:
        sys.exit(f"Stopped: {what} failed ({x['error']}: {x['message']}).")
    return x


def load(name, default):
    return json.load(open(path(name))) if os.path.exists(path(name)) else default


def save(name, x):
    with open(path(name) + '.tmp', 'w') as f:
        json.dump(x, f, indent=1, sort_keys=True)
    os.replace(path(name) + '.tmp', path(name))


def bars(symbols, start, end, adjustment):
    out = defaultdict(list)
    symbols = sorted(symbols)
    for a in range(0, len(symbols), 150):
        page = None
        while True:
            p = dict(symbols=','.join(symbols[a:a + 150]), timeframe='1Day', start=start, end=end, limit=10000, adjustment=adjustment, feed='sip')
            if page:
                p['page_token'] = page
            r = must(req('GET', DATA + '/stocks/bars', p), 'price download')
            for s, b in (r.get('bars') or {}).items():
                out[s] += [(x['t'][:10], x['c'], x['v']) for x in b]
            page = r.get('next_page_token')
            if not page:
                break
    return out


def rank(companies, history, days):
    last60, first = set(days[-60:]), set(days[-132:-122])
    recent = set(days[-5:])
    price, groups, why = {}, defaultdict(list), Counter()
    for c in companies:
        b = history.get(c['ticker'])
        if not b or b[-1][0] not in recent:
            why['no recent price'] += 1
            continue
        if not any(x[0] in first for x in b):
            why['too new'] += 1
            continue
        v = [x[1] * x[2] for x in b if x[0] in last60]
        if len(v) < 50:
            why['trades too rarely'] += 1
            continue
        if b[-1][1] < MIN_PRICE:
            why[f'under ${MIN_PRICE:g} a share'] += 1
            continue
        m = st.median(v)
        if not MIN_DV <= m <= MAX_DV:
            why['trades too little' if m < MIN_DV else 'trades too much'] += 1
            continue
        price[c['ticker']] = b[-1][1]
        groups[c['group']].append((float(c['gp_to_assets']), c['ticker']))
    score = {}
    for g, x in groups.items():
        if len(x) >= MIN_GROUP:
            for k, (v, t) in enumerate(sorted(x)):
                score[t] = ((k + 0.5) / len(x), v, g)
    why['industry group too small'] = len(price) - len(score)
    print('Left out:', dict(why))
    return score, price


def plan(score, price, held, value):
    sells = [s for s in held if s not in score or score[s][0] < KEEP_AT]
    keep = [s for s in held if s not in sells]
    count = Counter(score[s][2] for s in keep)
    cash = value - sum(held[s] * price.get(s, 0) for s in keep)
    target, buys = value / SLOTS, []
    for t in sorted((t for t in score if score[t][0] >= BUY_AT), key=lambda t: (-score[t][0] - score[t][1] * 1e-6, t)):
        if len(keep) + len(buys) >= SLOTS or cash < target * 0.5:
            break
        if t in keep or count[score[t][2]] >= PER_GROUP:
            continue
        q = int(min(target, cash) // price[t])
        if q < 1:
            continue
        buys.append((t, q))
        cash -= q * price[t]
        count[score[t][2]] += 1
    return sells, buys


def add(state, today, side, symbol, qty):
    state['orders'][f'GP-{today}-{side}-{symbol}'] = dict(symbol=symbol, side=side, asked=qty, filled=0.0, price=None, sent=False, done=False, note='')


def send(state, cid):
    o = state['orders'][cid]
    symbol, side, qty = o['symbol'], o['side'], o['asked']
    r = req('POST', TRADE + '/orders', body=dict(symbol=symbol, qty=str(qty), side=side, type='market', time_in_force='day', client_order_id=cid))
    failed = 'error' in r and r['error'] != 0 and 'client_order_id' not in r['message']
    o.update(sent=True, done=failed, note=r['message'] if failed else '')
    save('state.json', state)


def collect(state, today, wait=0):
    end = time.time() + wait
    while True:
        open_ = [c for c, o in state['orders'].items() if not o['done']]
        if not open_:
            return
        got = must(req('GET', TRADE + '/orders', dict(status='all', limit=500, direction='asc', after=min(c[3:13] for c in open_) + 'T00:00:00Z')), 'order check')
        found = {x['client_order_id']: x for x in got}
        for cid in open_:
            o, r = state['orders'][cid], found.get(cid)
            if r is None:
                if cid[3:13] < today:
                    o.update(done=True, note='never sent')
                continue
            o['sent'] = True
            q, p = float(r.get('filled_qty') or 0), float(r.get('filled_avg_price') or 0)
            new = q - o['filled']
            if new > 0:
                spent = q * p - o['filled'] * (o['price'] or 0)
                sign = 1 if o['side'] == 'buy' else -1
                state['cash'] -= sign * spent
                state['held'][o['symbol']] = state['held'].get(o['symbol'], 0) + sign * new
                if abs(state['held'][o['symbol']]) < 1e-6:
                    del state['held'][o['symbol']]
                o['filled'], o['price'] = q, p
            if r.get('status') in ('filled', 'canceled', 'expired', 'rejected', 'done_for_day', 'replaced'):
                o['done'] = True
                o['note'] = '' if r['status'] == 'filled' else r['status']
        save('state.json', state)
        if all(o['done'] for o in state['orders'].values()) or time.time() >= end:
            return
        time.sleep(5)


def basket(state, days):
    b = state['basket']
    h = bars(b['symbols'], b['from'], days[-1], 'split')
    g = [x[-1][1] / x[0][1] for x in h.values() if x and x[0][0] == b['from'] and x[0][1] > 0]
    return b['level'] * (st.mean(g) if g else 1.0)


def status(state, value, level, today):
    gain, other = value / START_CASH - 1, level - 1
    n = len(state['history'])
    rows = '\n'.join(f"| {s} | {q:g} | {state['names'].get(s, '')} |" for s, q in sorted(state['held'].items()))
    bad = [f"{o['symbol']} ({o['side']}): {o['note'] or 'waiting'}" for c, o in state['orders'].items() if o['asked'] - o['filled'] > 1e-6 and c[3:13] >= state['history'][-5:][0][0]]
    text = f"""# Paper test: gross profit in small stocks

Simulated money only. Updated {today}.

| | Now | Since {state['started']} |
|---|---|---|
| Paper money | ${value:,.0f} | {gain:+.1%} |
| Average small stock it could have picked | | {other:+.1%} |
| Difference | | {gain - other:+.1%} |

- Days recorded: {n}. A few months cannot prove or disprove the rule. This checks that orders fill and what they cost.
- It checks for changes every trading day. Next check: {state['next']}.
- Stocks held: {len(state['held'])} of {SLOTS}. Cash: ${state['cash']:,.0f}.
- Orders not fully filled: {', '.join(bad[-12:]) if bad else 'none'}.

| Stock | Shares | Company |
|---|---|---|
{rows}
"""
    open(path('STATUS.md'), 'w').write(text)


def main():
    live = '--plan' in sys.argv or '--send' in sys.argv
    if not os.environ.get('ALPACA_KEY') or not os.environ.get('ALPACA_SECRET'):
        print('No paper keys yet. Add ALPACA_KEY and ALPACA_SECRET, then run again. Nothing was sent.')
        return
    acct = must(req('GET', TRADE + '/account'), 'account check')
    if not str(acct.get('account_number', '')).startswith('PA'):
        sys.exit('Stopped: this is not a paper account.')
    clock = must(req('GET', TRADE + '/clock'), 'market clock')
    today = clock['timestamp'][:10]
    d = dt.date.fromisoformat(today)
    cal = [x['date'] for x in must(req('GET', TRADE + '/calendar', dict(start=str(d - dt.timedelta(300)), end=str(d + dt.timedelta(150)))), 'market calendar')]
    days, ahead = [x for x in cal if x < today], [x for x in cal if x > today]
    state = load('state.json', None)
    if state:
        collect(state, today)
        last = max(c[3:13] for c in state['orders']) if state['orders'] else ''
        if last and last < today and all(o['note'] == 'never sent' for c, o in state['orders'].items() if c[3:13] == last):
            state['next'] = today
    companies = list(csv.DictReader(open(path('companies.csv'))))
    made = open(path('companies_date.txt')).read().strip()
    stop = os.path.exists(path('STOP'))
    due = state is None or today >= state['next']
    if live and not clock['is_open']:
        print('Market is closed. No orders sent.')
        due = False
    positions = {p['symbol']: p for p in must(req('GET', TRADE + '/positions'), 'positions')}
    if state:
        last_price = state.setdefault('last_price', {})
        for s in list(state['held']):
            if any(o['symbol'] == s and not o['done'] for o in state['orders'].values()):
                continue
            if s in positions:
                state['held'][s] = float(positions[s]['qty'])
                last_price[s] = float(positions[s]['current_price'])
            elif s in last_price:
                state['cash'] += state['held'].pop(s) * last_price.pop(s)
                print(f'{s} is no longer in the account, so its last value was moved to cash.')
    worth = lambda: state['cash'] + sum(q * float(positions[s]['current_price']) for s, q in state['held'].items() if s in positions)
    if due and not stop:
        if (d - dt.date.fromisoformat(made)).days > MAX_LIST_AGE:
            print(f'The company list is from {made}, too old to pick stocks. No orders sent.')
            due = False
    if due and not stop:
        assets = {a['symbol']: a['name'] for a in must(req('GET', TRADE + '/assets', dict(status='active', asset_class='us_equity')), 'stock list') if a.get('tradable')}
        companies = [c for c in companies if c['ticker'] in assets and not NOT_COMMON.search(assets[c['ticker']])]
        history = bars([c['ticker'] for c in companies], days[-135], days[-1], 'raw')
        score, price = rank(companies, history, days)
        print(f'{len(companies)} companies checked, {len(score)} can be ranked')
        if len(score) < 300:
            sys.exit('Stopped: too few stocks could be ranked, so the data looks incomplete. No orders sent.')
        held = dict(state['held']) if state else {}
        clash = [s for s in positions if s not in held]
        value = worth() if state else START_CASH
        price.update({s: float(positions[s]['current_price']) for s in held if s in positions})
        sells, buys = plan({s: v for s, v in score.items() if s not in clash}, price, held, value)
        need = sum(q * price[t] for t, q in buys) - sum(held[s] * price.get(s, 0) for s in sells)
        if need > float(acct.get('buying_power') or 0):
            sys.exit('Stopped: the paper account does not have enough buying power. No orders sent.')
        if len(sells) > MAX_SELLS:
            sys.exit(f'Stopped: {len(sells)} sells at once looks like a data problem. No orders sent.')
        print('SELL', sells)
        print('BUY', [f'{q} {t}' for t, q in buys])
        if not live:
            print('Practice run only. No orders sent.')
            return
        names = {c['ticker']: c['name'] for c in companies}
        if state is None:
            state = dict(started=today, cash=START_CASH, held={}, orders={}, history=[], names={}, basket=dict(symbols=sorted(score), **{'from': days[-1]}, level=1.0))
        else:
            if len([x for x in days if x > state['basket']['from']]) >= BASKET_SESSIONS:
                state['basket'] = dict(symbols=sorted(score), **{'from': days[-1]}, level=basket(state, days))
            old = [c for c, o in state['orders'].items() if o['done']]
            for c in sorted(old, key=lambda c: c[3:13])[:-200]:
                del state['orders'][c]
        state['next'] = ahead[SESSIONS - 1]
        state['names'].update({t: names[t] for t, _ in buys})
        save('state.json', state)
        for s in sells:
            add(state, today, 'sell', s, held[s])
        for t, q in buys:
            add(state, today, 'buy', t, q)
        save('state.json', state)
    if stop:
        print('STOP file found. No orders sent.')
    if state is None or '--send' not in sys.argv:
        return
    ready = [c for c, o in state['orders'].items() if not o['sent'] and not o['done'] and c[3:13] == today]
    if ready and clock['is_open'] and not stop:
        for side in ('sell', 'buy'):
            for c in ready:
                if state['orders'][c]['side'] == side:
                    send(state, c)
            collect(state, today, wait=int(os.environ.get('FILL_WAIT', '120')))
    positions = {p['symbol']: p for p in must(req('GET', TRADE + '/positions'), 'positions')}
    value, level = worth(), basket(state, days) if state['basket']['from'] < days[-1] else state['basket']['level']
    state['history'] = [h for h in state['history'] if h[0] != today] + [[today, round(value, 2), round(level, 5)]]
    save('state.json', state)
    status(state, value, level, today)
    print(f"Value ${value:,.2f}, {len(state['held'])} stocks held, next check {state['next']}")


if __name__ == '__main__':
    main()
