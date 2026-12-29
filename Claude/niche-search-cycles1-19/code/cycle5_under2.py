import sys; sys.path.insert(0,'/home/claude/work/ind/code')
import datetime as dt, cycle5_checks as k
low=set()
for x in open(k.R+'data/insider_I1_under2.txt').read().strip().split(';'):
    p=x.split(',')
    for v in p[1:]: low.add((p[0],str(dt.date(1970,1,1)+dt.timedelta(int(v)+13000))))
print('\nunder $2 list',len(low),sum(int(x) for y in open(k.R+'data/insider_I1_under2.txt').read().strip().split(';') for x in y.split(',')[1:]))
a=[r for r in k.rows if (r['ticker'],r['filed']) not in low]; b=[r for r in k.rows if (r['ticker'],r['filed']) in low]
print('events that were really under $2:',len(b),k.by(b)); print('CORRECTED all',k.by(a)); print('CORRECTED net 1%',k.by(a,cost=.01))
print('to 2014',k.by([r for r in a if r['entry'][:4]<='2014'])); print('2015 on',k.by([r for r in a if r['entry'][:4]>'2014'])); print('2020-2022',k.by([r for r in a if r['entry'][:4]>='2020']))
for lo,hi in ((-1,-.3),(-.3,-.1),(-.1,.1),(.1,9)): print('prior 6m',lo,hi,k.by([r for r in a if lo<=float(r['momentum126'])<hi]))
print('hold 21',k.by([r for r in a if r['matched21']],'matched21')); print('hold 21 net 1%',k.by([r for r in a if r['matched21']],'matched21',.01))
