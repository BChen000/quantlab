import json, re, html, collections, sys, datetime as dt
sys.path.insert(0,'code'); O='/home/claude/sec/tot/'; L=json.load(open('/home/claude/sec/tot_index.json')); N=r'\$\s?(\d{1,4}(?:,\d{3})?(?:\.\d{1,4})?)'; R=[];K=collections.Counter()
import os
for a,(d,u,c) in sorted(L.items(),key=lambda x:x[1][0]):
    if not os.path.exists(O+a): K['missing']+=1; continue
    raw=open(O+a,encoding='latin1').read(); h=raw[:12000]; m=re.search(r'SUBJECT COMPANY:(.*?)(FILED BY:|</SEC-HEADER>|$)',h,re.S); s=m.group(1) if m else ''; ck=re.search(r'CENTRAL INDEX KEY:\s*(\d+)',s); nm=re.search(r'COMPANY CONFORMED NAME:\s*(.+)',s)
    if not ck: K['no subject']+=1; continue
    t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',raw)).replace('\xa0',' ')); b=t[:90000]
    P=[(m.start(),float(m.group(1).replace(',',''))) for m in re.finditer(N+r' (?:in cash )?(?:net )?(?:per|for each|a) (?:share|ADS|unit)|(?:price|purchase price|offer price) (?:of|equal to|per share of) '+N,b,re.I) if m.group(1)]
    P+= [(m.start(),float(m.group(1).replace(',',''))) for m in re.finditer(r'(?:price of|at a price of|equal to|for) '+N+r',? (?:per|for each|net|in cash|without)',b,re.I)]
    P=[p for p in sorted(P) if p[1]>=.05 and not re.search(r'par value.{0,25}$',b[max(0,p[0]-40):p[0]],re.I)]; q=collections.Counter(p[1] for p in P[:12]); price=q.most_common(1)[0][0] if q else None
    allsh=bool(re.search(r'\b(all|any and all)( of)?( the)?( issued and)?( outstanding| shares)',b[:25000],re.I)); part=bool(re.search(r'purchase (for cash )?up to [\d,]+ (shares|of the)|up to an aggregate of [\d,]+ shares',b[:25000],re.I)); ex=bool(re.search(r'exchange offer|shares of [A-Z][\w ]{2,40} common stock (and|for each)|stock consideration|fraction of a share of',b[:25000],re.I)); cvr=bool(re.search(r'contingent value right|CVR|contingent (cash )?payment right',b[:60000])); cs=re.search(r'\(Title of Class of Securities\)',b,re.I); ti=b[max(0,cs.start()-300):cs.start()] if cs else ''; fund=bool(re.search(r'limited partnership|units? of|beneficial interest|preferred|notes|warrants',ti,re.I) and not re.search('common|ordinary',ti,re.I))
    R.append(dict(acc=a,filed=d,cik=int(ck.group(1)),name=nm.group(1).strip() if nm else '',price=price,seen=q.most_common(3),all=allsh,partial=part,exchange=ex,cvr=cvr,fund=fund))
import c7_run as X
for r in R:
    j=X.tick(r['cik'],dt.date.fromisoformat(r['filed'])); r['tick']=X.keys[j] if j is not None else None
json.dump(R,open('/home/claude/sec/tot_terms.json','w'),indent=1); Z=[r for r in R if r['tick']]; print(K,'offers',len(R),'listed target',len(Z),'partial',sum(r['partial'] for r in Z),'exchange',sum(r['exchange'] for r in Z),'fund',sum(r['fund'] for r in Z),'cvr',sum(r['cvr'] for r in Z),'no price',sum(r['price'] is None for r in Z),'not all',sum(not r['all'] for r in Z))
for r in Z[::max(1,len(Z)//22)]: print({k:r[k] for k in ('tick','filed','name','price','partial','exchange','cvr','seen')})
