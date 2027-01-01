import json,re,html,collections
c=json.load(open('cand.json')); cnt=collections.Counter(); out=[]
for cik,d,p,i,j,ok,g in c['act']:
    if not ok: continue
    t=open('tx/'+p.split('/')[-1],errors='replace').read(); a=re.search(r'<ACCEPTANCE-DATETIME>(\d{14})',t); hm=a.group(1)[8:12] if a else ''
    b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',t.split('<TEXT>',1)[-1][:400000])))
    nom=bool(re.search(r'nominat|nominee|director candidate|elect(?:ion)? (?:of )?(?:its|our|three|two|four|five|six|a) ',b,re.I)); let=bool(re.search(r'open letter|letter to (?:the )?(?:board|share|stock|fellow)|Dear (?:fellow|members|share|stock|board)|presentation',b,re.I)); pr=bool(re.search(r'press release|PRNewswire|Business ?Wire|GlobeNewswire',b,re.I))
    sub=re.search(r'SUBJECT COMPANY:.*?COMPANY CONFORMED NAME:\s*(.*?)\n',t,re.S); fil=re.search(r'FILED BY:.*?COMPANY CONFORMED NAME:\s*(.*?)\n',t,re.S)
    when='before open' if hm<'0930' else 'after close' if hm>='1600' else 'during'
    cnt['all']+=1; cnt['names nominees']+=nom; cnt['letter']+=let; cnt['nominees+letter']+=nom and let; cnt[('n+l ' if nom and let else 'other ')+when]+=1
    out.append(dict(d=d,hm=hm,sub=sub.group(1) if sub else '',fil=fil.group(1) if fil else '',nom=nom,let=let,pr=pr,when=when,i=i,j=j,gap=[k for k in g if 10<=k<=120],p=p))
json.dump(out,open('act.json','w')); print(cnt)
for x in out:
    if x['nom'] and x['let']: print(x['d'],x['hm'],x['sub'][:30],'|',x['fil'][:34],x['gap'][:2],'PR' if x['pr'] else '')
print(collections.Counter(x['d'][:4] for x in out if x['nom'] and x['let']))
