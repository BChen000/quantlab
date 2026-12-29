from sensitivity import ROOT,U,load,quote
import pandas as pd,numpy as np,json,hashlib,collections
src=ROOT.parent/'btc-explore-aflow-20261227'; tr=ROOT.parent/'btc-explore-tardis-kraken-20261227'
def pins(p): return {x['day']:x['sha256'] for x in map(json.loads,p.read_text().splitlines()) if x.get('status')==200}
qp=pins(src/'quote-acquisition.jsonl');tp=pins(tr/'acquisition.jsonl')
tot=collections.Counter()
for day in sorted(qp)[6:]:
 q=load(src/'quotes'/f'{day}.csv.gz',qp[day],'kraken',day)
 p=tr/'data'/f'{day}.csv.gz';assert hashlib.sha256(p.read_bytes()).hexdigest()==tp[day]
 z=pd.read_csv(p);l=z.local_timestamp.to_numpy('int64');e=z.timestamp.to_numpy('int64');dup=z.duplicated(keep=False).to_numpy()
 for t in range(q[0]+300*U,q[0]+86400*U-300*U,300*U):
  tot['planned']+=1
  # first failure categories, same order as original feature construction
  js=[quote(q,t-k*60*U,False) for k in range(6)]
  if any(r[0] is None for r in js):
   tot['six_boundary_quote_failure']+=1
   for _,reason in js:
    if reason!='ok':tot['boundary_'+reason]+=1
   continue
  lo,hi=np.searchsorted(l,[t-60*U,t]);keep=(e[lo:hi]>=t-60*U)&(e[lo:hi]<t)
  if np.any(dup[lo:hi][keep]):tot['ambiguous_duplicate_trade_window']+=1;continue
  if not np.any(keep):tot['no_trade_window']+=1;continue
  stop=js[0][0][0]+1;start=js[1][0][0];a=q[3][start:stop]
  if stop<=start+1 or not np.all(np.isfinite(a)&(a>0)) or np.any(a[:,0]>=a[:,1]) or np.any(np.diff(q[1][start:stop])==0) or np.any(q[2][start:stop]>=t):tot['ofi_sequence_invalid']+=1;continue
  tot['features']+=1
print(json.dumps(tot,indent=2))
