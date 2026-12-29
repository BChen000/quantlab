import re,json
from pathlib import Path
from datetime import date
kw=r'\b(?:low water|high water|low-water|high-water|water level[s]?|flood\w*|ice|icy|freez\w*|fog|grounding[s]?|grounded|drought|hurricane[s]?|storm[s]?|lock[s]?\s+(?:closure[s]?|delay[s]?|clos\w+|congestion|restrict\w+)|(?:draft|tow size|tow-size|navigation|navigational)\s+restrict\w+|clos\w+\s+lock[s]?|navigable|closur\w*|clos(?:ed|ing)|delay\w*|disrupt\w*|interrupt\w*|shoal\w*|restrict\w*|halt\w*|suspend\w*|snow\w*)\b'
geo=r'\b(?:barge[s]?|lock[s]?|Mississippi|Illinois River|Ohio River|waterway[s]?|inland|Intracoastal|towboat[s]?|river|channel[s]?|Corps|USACE|USCG)\b'
records={}
for p in sorted(Path('.').glob('20*.txt')):
 text=' '.join(p.read_text().split());dt=date.fromisoformat(p.stem);datestr=dt.strftime('%B')+' '+str(dt.day)+', '+str(dt.year)
 if datestr not in text[:1500]: print('DATE MISSING',p,datestr);continue
 hits=[]
 for m in re.finditer(kw,text,re.I):
  start=max(0,m.start()-140);end=min(len(text),m.end()+175);snip=text[start:end]
  if not re.search(geo,snip,re.I):continue
  if hits and start<hits[-1][1]: hits[-1][1]=max(end,hits[-1][1]);continue
  hits.append([start,end])
 records[p.stem]=[text[a:b] for a,b in hits]
Path('candidates_broad.json').write_text(json.dumps(records,indent=2))
old=json.loads(Path('candidates.json').read_text());
for d,s in records.items():
 if s and not old[d]: print(d, '|', ' || '.join(s))
print('N issues',len(records),'with candidates',sum(bool(s) for s in records.values()))
