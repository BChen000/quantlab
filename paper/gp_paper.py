import csv, datetime as dt, json, os, re, statistics as st, sys, time, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict

TRADE = 'https://paper-api.alpaca.markets/v2'
DATA = 'https://data.alpaca.markets/v2'
NEWS = 'https://data.alpaca.markets/v1beta1/news'
HERE = os.path.dirname(os.path.abspath(__file__))
START_CASH, SLOTS, PER_GROUP, SESSIONS = 10000.0, 40, 4, 1
BUY_AT, KEEP_AT, MIN_GROUP = 0.8, 0.6, 5
MIN_PRICE, MIN_DV, MAX_DV = 2.0, 2e5, 2e7
MAX_LIST_AGE = 100
MAX_SELLS, BASKET_SESSIONS = 15, 21
BOOKS = {'rule': ('state.json', 'GP', 'Plain rule (tracked, no orders)'), 'ai': ('state_ai.json', 'AI', 'AI investor')}
TRACKED, TRACKED_COST = ('rule',), 0.0017
LABELS = ('avoid', 'ok', 'good')
KINDS = ('dilution', 'distress', 'delisting', 'accounting', 'guidance_cut', 'lost_business', 'takeover', 'guidance_raise', 'big_contract', 'strong_results', 'buyback', 'other')
AVOID_DAYS, MAX_AVOID, MAX_GOOD, SPARE = 30, 10, 10, 15
FORMS = {'8-K', '10-K', '10-Q', 'S-1', 'S-3', '424B3', '424B4', '424B5', 'NT 10-K', 'NT 10-Q', '25', '25-NSE', '15-12B', 'SC TO-T', 'SC TO-I', 'DEFM14A', 'PREM14A'}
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


def plan(score, price, held, value, first=()):
    sells = [s for s in held if s not in score or score[s][0] < KEEP_AT]
    keep = [s for s in held if s not in sells]
    count = Counter(score[s][2] for s in keep)
    cash = value - sum(held[s] * price.get(s, 0) for s in keep)
    target, buys = value / SLOTS, []
    for t in sorted((t for t in score if score[t][0] >= BUY_AT), key=lambda t: (t not in first, -score[t][0] - score[t][1] * 1e-6, t)):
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


def add(state, prefix, today, side, symbol, qty):
    state['orders'][f'{prefix}-{today}-{side}-{symbol}'] = dict(symbol=symbol, side=side, asked=qty, filled=0.0, price=None, sent=False, done=False, note='')


def send(state, cid, book):
    o = state['orders'][cid]
    symbol, side, qty = o['symbol'], o['side'], o['asked']
    r = req('POST', TRADE + '/orders', body=dict(symbol=symbol, qty=str(qty), side=side, type='market', time_in_force='day', client_order_id=cid))
    failed = 'error' in r and r['error'] != 0 and 'client_order_id' not in r['message']
    o.update(sent=True, done=failed, note=r['message'] if failed else '')
    save(BOOKS[book][0], state)


def collect(state, today, book, wait=0):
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
        save(BOOKS[book][0], state)
        if all(o['done'] for o in state['orders'].values()) or time.time() >= end:
            return
        time.sleep(5)


def basket(state, days):
    b = state['basket']
    h = bars(b['symbols'], b['from'], days[-1], 'split')
    g = [x[-1][1] / x[0][1] for x in h.values() if x and x[0][0] == b['from'] and x[0][1] > 0]
    return b['level'] * (st.mean(g) if g else 1.0)


def status(states, value, today):
    names = {k: v[2] for k, v in BOOKS.items()}
    level = states['rule']['history'][-1][2]
    lines = '\n'.join(f"| {names[k]} | ${value[k]:,.0f} | {value[k] / START_CASH - 1:+.1%} | {len(x['held'])} | ${x['cash']:,.0f} |" for k, x in states.items())
    text = f"""# AI investor: small stocks with high gross profit

Fake money only. Updated {today}. Started {states['rule']['started']} with ${START_CASH:,.0f} each.

| Portfolio | Now | Gain | Stocks | Cash |
|---|---|---|---|---|
{lines}
| Average small stock it could have picked | | {level - 1:+.1%} | | |

- Days recorded: {len(states['rule']['history'])}. A few months cannot prove or disprove either one.
- The plain rule sends no orders. It is only tracked, to see if the AI adds anything.
- Both check every trading day. The AI's reasons are in `ai/today.md`, its grades in `ai/scorecard.json`.
"""
    for k, x in states.items():
        recent = x['history'][-5:][0][0]
        bad = [f"{o['symbol']} ({o['side']}): {o['note'] or 'waiting'}" for c, o in x['orders'].items() if o['asked'] - o['filled'] > 1e-6 and c[3:13] >= recent]
        text += f"\n## {names[k]}\n\nOrders not fully filled lately: {', '.join(bad[-12:]) if bad else 'none'}.\n\n| Stock | Shares | Company |\n|---|---|---|\n"
        text += '\n'.join(f"| {s} | {q:g} | {x['names'].get(s, '')} |" for s, q in sorted(x['held'].items())) + '\n'
    open(path('STATUS.md'), 'w').write(text)


def read_notes(today, allowed):
    f = path('ai/notes.json')
    try:
        x = json.load(open(f))
        if x.get('date') != today:
            print('No AI notes for today. The AI portfolio follows the plain rule.')
            return {}
        out = {}
        for t, n in x['notes'].items():
            if t in allowed and n.get('label') in LABELS and n.get('kind') in KINDS and str(n.get('source', '')).startswith('https://'):
                out[t] = dict(label=n['label'], kind=n['kind'], why=str(n.get('why', ''))[:200], source=str(n['source'])[:300])
        count = Counter(n['label'] for n in out.values())
        if count['avoid'] > MAX_AVOID or count['good'] > MAX_GOOD:
            print('Too many strong AI labels in one day, so today they are ignored.')
            return {}
        return out
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        print('AI notes could not be read. The AI portfolio follows the plain rule.')
        return {}


def latest(symbols, days):
    out = {}
    if not symbols:
        return out
    symbols, end = sorted(symbols), (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=16)).strftime('%Y-%m-%dT%H:%M:%SZ')
    for s, b in bars(symbols, days[-3], days[-1], 'split').items():
        if b:
            out[s] = b[-1][1]
    page = None
    for _ in range(40):
        p = dict(symbols=','.join(symbols), timeframe='5Min', start=(dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=7)).strftime('%Y-%m-%dT%H:%M:%SZ'), end=end, limit=10000, adjustment='split', feed='sip')
        if page:
            p['page_token'] = page
        r = req('GET', DATA + '/stocks/bars', p)
        if 'error' in r:
            break
        for s, b in (r.get('bars') or {}).items():
            out[s] = b[-1]['c']
        page = r.get('next_page_token')
        if not page:
            break
    return out


def scorecard(states, days):
    x = states.get('ai')
    if not x or not x.get('decisions'):
        return
    d = x['decisions']
    first = min(v['close_before'] for v in d)
    h = {t: {b[0]: b[1] for b in v} for t, v in bars({v['ticker'] for v in d}, first, days[-1], 'split').items()}
    levels = {}
    for v in d:
        for n in (5, 21, 63):
            later = [q for q in days if q > v['date']]
            if str(n) in v['result'] or len(later) < n:
                continue
            end, p = later[n - 1], h.get(v['ticker'], {})
            if v['date'] not in p:
                continue
            last = [q for q in p if q <= end]
            key = (v['date'], end)
            if key not in levels:
                b = bars(x['basket']['symbols'], v['date'], end, 'split')
                g = [z[-1][1] / z[0][1] for z in b.values() if z and z[0][0] == v['date'] and z[0][1] > 0]
                levels[key] = st.mean(g) if g else 1.0
            v['result'][str(n)] = round(p[max(last)] / p[v['date']] - levels[key], 4)
    table = {}
    for by in ('label', 'kind'):
        for n in ('5', '21', '63'):
            groups = defaultdict(list)
            for v in d:
                if n in v['result']:
                    groups[v[by]].append(v['result'][n])
            for g, z in groups.items():
                table[f'{by}:{g}:{n}d'] = dict(count=len(z), beat_average_by=round(st.mean(z), 4), luck=round(st.stdev(z) / len(z) ** 0.5, 4) if len(z) > 1 else None, enough=len(z) >= 30)
    sold = [dict(ticker=t['ticker'], bought=t['bought'], sold=t['sold'], gain=t['gain']) for t in x.get('trades', [])[-40:]]
    save('ai/scorecard.json', dict(updated=days[-1], note='Result = stock return minus the average small stock after 5, 21 or 63 trading days. Luck = one standard error. Only groups with enough = true may change a guideline.', summary=table, decisions=d[-150:], finished_trades=sold))


def watch(states, score, names, ciks, clash, today, now):
    held = {s for x in states.values() if x for s in x['held']}
    count, extra = Counter(), []
    for t in sorted((t for t in score if score[t][0] >= BUY_AT and t not in clash), key=lambda t: (-score[t][0] - score[t][1] * 1e-6, t)):
        if t in held or count[score[t][2]] >= PER_GROUP + 1:
            continue
        count[score[t][2]] += 1
        extra.append(t)
        if len(extra) >= max(SLOTS - len(held), 0) + SPARE:
            break
    pool = sorted(held | set(extra))
    out = {t: dict(name=names.get(t, ''), held=[k for k, x in states.items() if x and t in x['held']], rank_in_industry=round(score[t][0], 2) if t in score else None, news=[], filings=[]) for t in pool}
    since = (now - dt.timedelta(4)).strftime('%Y-%m-%dT%H:%M:%SZ')
    for a in range(0, len(pool), 40):
        page = None
        for _ in range(10):
            p = dict(symbols=','.join(pool[a:a + 40]), start=since, limit=50, sort='desc')
            if page:
                p['page_token'] = page
            r = req('GET', NEWS, p)
            if 'error' in r:
                print('News lookup failed:', r['message'][:100])
                break
            for n in r.get('news', []):
                for t in n.get('symbols', []):
                    if t in out and len(n['symbols']) <= 5 and len(out[t]['news']) < 5:
                        out[t]['news'].append(dict(time=n['created_at'], url=n.get('url', '')))
            page = r.get('next_page_token')
            if not page:
                break
    contact = os.environ.get('SEC_CONTACT', '').strip()
    if '@' in contact:
        week = str(now.date() - dt.timedelta(7))
        for t in pool:
            if t not in ciks:
                continue
            time.sleep(0.2)
            try:
                with urllib.request.urlopen(urllib.request.Request(f'https://data.sec.gov/submissions/CIK{int(ciks[t]):010d}.json', headers={'User-Agent': f'quantlab paper test {contact}'}), timeout=60) as f:
                    z = json.loads(f.read())['filings']['recent']
            except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
                continue
            for form, day, items, acc, doc in zip(z['form'], z['filingDate'], z['items'], z['accessionNumber'], z['primaryDocument']):
                if day < week:
                    break
                if form in FORMS and len(out[t]['filings']) < 6:
                    out[t]['filings'].append(dict(form=form, date=day, items=items, url=f"https://www.sec.gov/Archives/edgar/data/{int(ciks[t])}/{acc.replace('-', '')}/{doc}"))
    save('ai/watch.json', dict(date=today, stocks=out))
    print(f"Watch list: {len(out)} stocks, {sum(bool(v['news']) for v in out.values())} with news, {sum(bool(v['filings']) for v in out.values())} with SEC filings")


def main():
    planning, sending, watching = '--plan' in sys.argv, '--send' in sys.argv, '--watch' in sys.argv
    live = planning or sending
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
    if watching and today not in cal:
        print('No trading today.')
        return
    days, ahead = [x for x in cal if x < today], [x for x in cal if x > today]
    states = {k: load(v[0], None) for k, v in BOOKS.items()}
    for k, x in states.items():
        if x and k not in TRACKED:
            collect(x, today, k)
            last = max(c[3:13] for c in x['orders']) if x['orders'] else ''
            if last and last < today and all(o['note'] == 'never sent' for c, o in x['orders'].items() if c[3:13] == last):
                x['next'] = today
    companies = list(csv.DictReader(open(path('companies.csv'))))
    made = open(path('companies_date.txt')).read().strip()
    stop = os.path.exists(path('STOP'))
    due = [k for k, x in states.items() if x is None or today >= x['next']]
    if live and not clock['is_open']:
        print('Market is closed. No orders sent.')
        due = []
    positions = {p['symbol']: p for p in must(req('GET', TRADE + '/positions'), 'positions')}
    real = {k: x for k, x in states.items() if x and k not in TRACKED}
    waiting = {o['symbol'] for x in real.values() for o in x['orders'].values() if not o['done']}
    owned, seen = Counter(), {}
    for x in real.values():
        owned.update(x['held'])
    if states['rule'] and states['rule']['held'] and (live or not watching):
        seen = latest(states['rule']['held'], days)
    for s, total in owned.items():
        if s in waiting:
            continue
        for x in real.values():
            if s not in x['held']:
                continue
            last_price = x.setdefault('last_price', {})
            if s in positions:
                q = float(positions[s]['qty'])
                if abs(q - total) > 1e-6:
                    x['held'][s] *= q / total
                last_price[s] = float(positions[s]['current_price'])
            elif s in last_price:
                x['cash'] += x['held'].pop(s) * last_price.pop(s)
                print(f'{s} is no longer in the account, so its last value was moved to cash.')
    worth = lambda k, x: x['cash'] + sum(q * (seen.get(s, 0) if k in TRACKED else float(positions[s]['current_price']) if s in positions else 0) for s, q in x['held'].items())
    if (due or watching) and (d - dt.date.fromisoformat(made)).days > MAX_LIST_AGE:
        print(f'The company list is from {made}, too old to pick stocks. No orders sent.')
        due, watching = [], False
    if stop:
        print('STOP file found. No orders sent.')
        due = []
    if due or watching:
        assets = {a['symbol']: a['name'] for a in must(req('GET', TRADE + '/assets', dict(status='active', asset_class='us_equity')), 'stock list') if a.get('tradable')}
        companies = [c for c in companies if c['ticker'] in assets and not NOT_COMMON.search(assets[c['ticker']])]
        history = bars([c['ticker'] for c in companies], days[-135], days[-1], 'raw')
        score, price = rank(companies, history, days)
        print(f'{len(companies)} companies checked, {len(score)} can be ranked')
        if len(score) < 300:
            sys.exit('Stopped: too few stocks could be ranked, so the data looks incomplete. No orders sent.')
        names = {c['ticker']: c['name'] for c in companies}
        clash = [s for s in positions if s not in owned]
        if watching:
            scorecard(states, days)
            if states['ai']:
                save(BOOKS['ai'][0], states['ai'])
            watch(states, score, names, {c['ticker']: c['cik'] for c in companies}, clash, today, dt.datetime.now(dt.timezone.utc))
            return
        price.update({s: float(positions[s]['current_price']) for s in owned if s in positions})
        plans, need = {}, 0
        for k in due:
            x = states[k]
            held, value = (dict(x['held']), worth(k, x)) if x else ({}, START_CASH)
            here = {**price, **{s: seen[s] for s in held if s in seen}} if k in TRACKED else price
            pool, first, notes = {s: v for s, v in score.items() if k in TRACKED or s not in clash}, set(), {}
            if k == 'ai':
                notes = read_notes(today, set(pool) | set(held))
                avoid = dict(x['avoid']) if x else {}
                for t, n in notes.items():
                    if n['label'] == 'avoid':
                        avoid[t] = str(d + dt.timedelta(AVOID_DAYS))
                    else:
                        avoid.pop(t, None)
                avoid = {t: v for t, v in avoid.items() if v > today}
                pool = {s: v for s, v in pool.items() if s not in avoid}
                first = {t for t, n in notes.items() if n['label'] == 'good'}
            sells, buys = plan(pool, here, held, value, first)
            if len(sells) > MAX_SELLS + (MAX_AVOID if k == 'ai' else 0):
                sys.exit(f'Stopped: {len(sells)} sells at once looks like a data problem. No orders sent.')
            if k not in TRACKED:
                need += sum(q * price[t] for t, q in buys) - sum(held[s] * price.get(s, 0) for s in sells)
            plans[k] = (sells, buys, notes, avoid if k == 'ai' else {}, held)
            print(f'[{BOOKS[k][2]}] SELL', sells)
            print(f'[{BOOKS[k][2]}] BUY', [f'{q} {t}' for t, q in buys])
        if need > float(acct.get('buying_power') or 0):
            sys.exit('Stopped: the paper account does not have enough buying power. No orders sent.')
        if not live:
            print('Practice run only. No orders sent.')
            return
        for k, (sells, buys, notes, avoid, held) in plans.items():
            x = states[k]
            if x is None:
                x = states[k] = dict(started=today, cash=START_CASH, held={}, orders={}, history=[], names={}, basket=dict(symbols=sorted(score), **{'from': days[-1]}, level=1.0))
                if k == 'ai':
                    x.update(avoid={}, decisions=[], trades=[], bought={})
            else:
                if len([q for q in days if q > x['basket']['from']]) >= BASKET_SESSIONS:
                    x['basket'] = dict(symbols=sorted(score), **{'from': days[-1]}, level=basket(x, days))
                old = [c for c, o in x['orders'].items() if o['done']]
                for c in sorted(old, key=lambda c: c[3:13])[:-200]:
                    del x['orders'][c]
            if k == 'ai':
                x['avoid'] = avoid
                x['decisions'] = [v for v in x['decisions'] if v['date'] != today] + [dict(date=today, close_before=days[-1], ticker=t, held=t in held, result={}, **n) for t, n in sorted(notes.items())]
                x['decisions'] = x['decisions'][-1500:]
            x['next'] = ahead[SESSIONS - 1]
            x['names'].update({t: names[t] for t, _ in buys})
            for s in sells:
                add(x, BOOKS[k][1], today, 'sell', s, held[s])
            for t, q in buys:
                add(x, BOOKS[k][1], today, 'buy', t, q)
            save(BOOKS[k][0], x)
    if not sending or not all(states.values()):
        return
    if clock['is_open'] and not stop:
        ready = {k: [c for c, o in x['orders'].items() if not o['sent'] and not o['done'] and c[3:13] == today] for k, x in states.items()}
        for side in ('sell', 'buy'):
            for k, x in states.items():
                if k in TRACKED:
                    continue
                for c in ready[k]:
                    if x['orders'][c]['side'] == side:
                        send(x, c, k)
            for k, x in states.items():
                if ready[k] and k not in TRACKED:
                    collect(x, today, k, wait=int(os.environ.get('FILL_WAIT', '90')))
        for k in TRACKED:
            x = states[k]
            seen.update(latest({x['orders'][c]['symbol'] for c in ready[k]}, days))
            for c in sorted(ready[k], key=lambda c: x['orders'][c]['side'] == 'buy'):
                o = x['orders'][c]
                s, sign = o['symbol'], 1 if o['side'] == 'buy' else -1
                if s not in seen:
                    o.update(done=True, sent=True, note='no price')
                    continue
                o.update(done=True, sent=True, filled=float(o['asked']), price=round(seen[s] * (1 + sign * TRACKED_COST), 4))
                x['cash'] -= sign * o['filled'] * o['price']
                x['held'][s] = x['held'].get(s, 0) + sign * o['filled']
                if abs(x['held'][s]) < 1e-6:
                    del x['held'][s]
    x = states['ai']
    for c, o in sorted(x['orders'].items()):
        if o['filled'] and o['side'] == 'buy' and o['symbol'] in x['held']:
            x['bought'][o['symbol']] = [c[3:13], o['price']]
    for c, o in sorted(x['orders'].items()):
        s = o['symbol']
        if o['filled'] and o['side'] == 'sell' and s not in x['held'] and s in x['bought'] and x['bought'][s][0] < c[3:13]:
            b = x['bought'].pop(s)
            x['trades'] = (x['trades'] + [dict(ticker=s, bought=b[0], sold=c[3:13], gain=round(o['price'] / b[1] - 1, 4))])[-400:]
    positions = {p['symbol']: p for p in must(req('GET', TRADE + '/positions'), 'positions')}
    value = {}
    for k, x in states.items():
        value[k] = worth(k, x)
        level = basket(x, days) if x['basket']['from'] < days[-1] else x['basket']['level']
        x['history'] = [h for h in x['history'] if h[0] != today] + [[today, round(value[k], 2), round(level, 5)]]
        save(BOOKS[k][0], x)
        print(f"[{BOOKS[k][2]}] value ${value[k]:,.2f}, {len(x['held'])} stocks held, next check {x['next']}")
    status(states, value, today)


if __name__ == '__main__':
    main()
