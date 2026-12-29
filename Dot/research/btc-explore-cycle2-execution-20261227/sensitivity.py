from pathlib import Path
import numpy as np, pandas as pd, json, hashlib, datetime as dt, collections
ROOT=Path(__file__).resolve().parent
U=10**6
def load(p,sha,venue,day):
 if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError('hash')
 z=pd.read_csv(p); s=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())*U
 if set(z.exchange)!={venue} or set(z.symbol)!={ 'XBT/USD' if venue=='kraken' else 'BTCUSD'}:raise ValueError('identity')
 l=z.local_timestamp.to_numpy('int64'); e=z.timestamp.to_numpy('int64')
 if np.any(np.diff(l)<0) or np.any((l<s)|(l>=s+86400*U)):raise ValueError('receipt')
 v=z[['bid_price','ask_price','bid_amount','ask_amount']].to_numpy(float)
 return s,l,e,v
def quote(q,t,strict=True):
 _,l,e,v=q;i=int(np.searchsorted(l,t))-1
 if i<0:return None,'missing'
 if t-l[i]>U or t-e[i]>U:return None,'stale'
 if i and l[i]==l[i-1]:return None,'ambiguous'
 if i+1<len(l) and l[i]==l[i+1]:return None,'ambiguous'
 if not np.all(np.isfinite(v[i])) or min(v[i])<=0 or v[i,0]>=v[i,1]:return None,'invalid'
 if (strict and e[i]>l[i]) or e[i]>=t:return None,'clock'
 return (i,v[i]),'ok'
def path(q,t,hold,fee,mode,venue):
 c=collections.Counter(); cash=1000.;held=0.;entrymid=exitmid=0.;f=fee/10000; done=False
 seen=set()
 # original Kraken uses all-or-none exact historical size test, plus its clock convention
 for side,base in [('buy',t),('sell',t+hold)]:
  for k in range(10 if mode=='retry' else 1):
   if side=='sell' and held<=1e-12: break
   if side=='buy' and cash<=1e-9:break
   c['attempts']+=1
   row,reason=quote(q,base+250000+k*U,not (venue=='kraken' and mode=='original'))
   if row is None:c[reason]+=1;continue
   i,(bid,ask,bq,aq)=row
   if i in seen:c['reused_quote']+=1;continue
   price=ask*1.0002 if side=='buy' else bid*.9998
   want=cash/(price*(1+f)) if side=='buy' else held
   cap=(aq if side=='buy' else bq)/10
   if venue=='kraken' and mode=='original':
    check=1000/ask if side=='buy' else entry_size
    if check>cap:c['size']+=1;continue
    qty=want
   else:qty=min(want,cap)
   if qty<=0:raise ValueError('nonpositive fill')
   seen.add(i);c['full' if qty==want else 'partial']+=1; c[side+'_fills']+=1
   if side=='buy':
    entry_size=1000/ask;held+=qty;cash=0. if qty==want else cash-qty*price*(1+f);entrymid+=qty*(ask+bid)/2
   else:
    held=0. if qty==want else held-qty;cash+=qty*price*(1-f);exitmid+=qty*(ask+bid)/2
   if cash< -1e-9 or held<0:raise ValueError('inventory')
   if qty==want:break
 if not c['buy_fills']:c['entry_misses']+=1
 elif held>1e-12:c['unresolved']+=1
 else:c['completed']+=1;done=True
 net=(cash/1000-1)*1e4 if held<=1e-12 else None
 gross=((exitmid/entrymid-1)*1e4 if venue=='kraken' and mode=='original' else (exitmid-entrymid)/1000*1e4) if done else 0. if not c['buy_fills'] else None
 return c,net,gross,(cash/1000-1)*1e4,held
def run():
 out={}
 for venue,days,fees in [('kraken',[f'2024-{i:02}-01' for i in range(7,13)],[10,38,80]),('binance-us',[f'2026-{i:02}-01' for i in range(5,13)],[2.5,5,10])]:
  src=ROOT.parent/('btc-explore-aflow-20261227' if venue=='kraken' else 'btc-explore-tardis-binanceus-btcusd-2026-20261227')
  rows=[json.loads(l) for l in (src/('quote-acquisition.jsonl' if venue=='kraken' else 'acquisition.jsonl')).read_text().splitlines()]
  pins={x['day']:x['sha256'] for x in rows if x.get('status')==200 and (venue=='kraken' or x['kind']=='quotes')}
  agg={}
  for day in days:
   q=load(src/('quotes/'+day+'.csv.gz' if venue=='kraken' else 'data/'+day+'-quotes.csv.gz'),pins[day],venue,day)
   step=300*U if venue=='kraken' else 900*U; hold=300*U if venue=='kraken' else 60*U
   times=range(q[0]+(step if venue=='kraken' else 0),q[0]+86400*U-(step if venue=='kraken' else 0),step)
   for fee in fees:
    for mode in ['original','retry']:
     key=f'{venue}/{fee}/{mode}'; a=agg.setdefault(key,dict(counts=collections.Counter(),net=[],gross=[],filled_net=[],lower=0.,residual=0.));busy=-1
     for t in times:
      a['counts']['planned']+=1
      if t<busy:
       a['counts']['busy_skips']+=1;a['net'].append(0.);a['gross'].append(0.);continue
      c,n,g,lb,held=path(q,t,hold,fee,mode,venue);a['counts'].update(c);a['lower']+=lb;a['residual']+=held
      if n is not None:a['net'].append(n)
      if g is not None:a['gross'].append(g)
      if c['completed']:a['filled_net'].append(n)
      if venue=='kraken' and c['buy_fills']:busy=q[0]+86400*U if held>1e-12 else t+hold+250000+(9*U if mode=='retry' else 0)
  for key,a in agg.items():
   n=a['counts']['planned'];u=a['counts']['unresolved']
   out[key]=dict(counts=dict(a['counts']),net_full_mean_bps=None if u else sum(a['net'])/n,gross_full_mean_bps=None if u else sum(a['gross'])/n,known_net_sum_bps=sum(a['net']),known_gross_sum_bps=sum(a['gross']),conditional_complete_mean_bps=float(np.mean(a['net'])) if a['net'] else None,completed_trade_mean_bps=float(np.mean(a['filled_net'])) if a['filled_net'] else None,conditional_algebraic_lower_mean_bps=a['lower']/n,upper_mean_bps=None if u else sum(a['net'])/n,residual_lots=a['residual'])
 print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':run()
