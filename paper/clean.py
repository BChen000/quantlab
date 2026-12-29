import os
import sys
from collections import Counter

import gp_paper as g


def main():
    acct = g.must(g.req('GET', g.TRADE + '/account'), 'account check')
    if not str(acct.get('account_number', '')).startswith('PA'):
        sys.exit('Stopped: this is not a paper account.')
    owned = set((g.load(g.BOOKS['ai'][0], None) or {}).get('held') or {})
    p = g.must(g.req('GET', g.TRADE + '/positions'), 'positions')
    o = g.must(g.req('GET', g.TRADE + '/orders', dict(status='open', limit=500)), 'orders')
    print('Kinds of positions:', dict(Counter(x['asset_class'] for x in p)), 'open orders:', dict(Counter(x['asset_class'] for x in o)))
    today = g.must(g.req('GET', g.TRADE + '/clock'), 'market clock')['timestamp'][:10]
    sent = g.must(g.req('GET', g.TRADE + '/orders', dict(status='all', limit=500, after=today + 'T00:00:00Z')), 'orders')
    owned |= {x['symbol'] for x in sent if x['client_order_id'][:3] in ('AI-', 'DT-')}
    old = [x for x in p if x['asset_class'] == 'us_equity' and x['symbol'] not in owned]
    print('Stock positions that are not from these bots:', len(old))
    if '--sell' not in sys.argv:
        import day_trader as d
        for s, x in d.book(today).items():
            now = {q['symbol']: float(q['current_price']) for q in p}.get(s)
            cost = x['paid'] / x['bought'] if x['bought'] else None
            print('Day trade', s, 'shares open', x['open'], 'bought at', cost, 'price now', now, 'sold for', round(x['got'], 2), 'stop %', x['stop'], 'target %', x['target'], 'stop order live', x['guarded'], 'buy order waiting', x['buying'])
        gap = sorted((float(x['avg_entry_price']) / float(x['lastday_price']) - 1, x['symbol']) for x in p if x['asset_class'] == 'us_equity' and float(x.get('lastday_price') or 0) > 0)
        if gap:
            print(f'Bought against the previous close: middle {gap[len(gap) // 2][0]:+.2%}, lowest {gap[0][1]} {gap[0][0]:+.2%}, highest {gap[-1][1]} {gap[-1][0]:+.2%}')
        double = [k for k, v in Counter((x['symbol'], x['side']) for x in sent if x['client_order_id'][:3] == 'AI-').items() if v > 1]
        print('Investor orders sent today:', sum(x['client_order_id'][:3] == 'AI-' for x in sent), 'sent twice:', double)
        return
    if not g.must(g.req('GET', g.TRADE + '/clock'), 'market clock')['is_open']:
        print('Market is closed, nothing sold.')
        return
    for x in o:
        if x['asset_class'] == 'us_equity' and x['client_order_id'][:3] not in ('GP-', 'AI-', 'DT-'):
            g.req('DELETE', g.TRADE + '/orders/' + x['id'])
    failed = 0
    for x in old:
        r = g.req('DELETE', g.TRADE + '/positions/' + x['symbol'])
        failed += 'error' in r
        print('Failed to sell' if 'error' in r else 'Sold', x['symbol'])
    if not failed and os.path.exists(g.path('CLEAN_ONCE')):
        os.remove(g.path('CLEAN_ONCE'))


if __name__ == '__main__':
    main()
