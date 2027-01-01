import json,re,html,collections,datetime as dt
A=json.load(open('am.json')); X=[]
NOM=r'nominat(?:e|es|ed|ing|ion)[^.]{0,160}(?:director|board|candidate|individual|person)|director nominee|nominees? (?:for|to)'
LET=r'open letter|(?:issued|sent|delivered|released|published)[^.]{0,80}(?:letter|presentation|press release)|letter to (?:the )?(?:board|share|stock|fellow)|Dear (?:fellow|members|share|stock|board)'
bad=0
for c,d,p,i,j in A:
    try: t=open('ta/'+p.split('/')[-1],errors='replace').read()
    except OSError: bad+=1; continue
    if '<TEXT>' not in t: bad+=1; continue
    a=re.search(r'<ACCEPTANCE-DATETIME>(\d{14})',t); hm=a.group(1)[8:12] if a else ''
    b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',t.split('<TEXT>',1)[-1][:600000])))
    m=re.search(r'Item 4\.?(.*?)Item 5',b,re.I|re.S); it=(m.group(1) if m else '')+' '+(b[b.find('Item 7'):] if 'Item 7' in b else '')
    X.append((c,d,hm,bool(re.search(NOM,it,re.I)),bool(re.search(LET,it,re.I)),p,i,j))
print('read',len(X),'bad',bad,'nominee words',sum(x[3] for x in X),'letter words',sum(x[4] for x in X),'both',sum(x[3] and x[4] for x in X))
B=json.load(open('act.json')); seen={}; ev=[]
cj={o[4]:o[0] for o in A}
Y=[(x[7],x[1],x[2],'13D/A',x[5]) for x in X if x[3] and x[4]]+[(x['j'],x['d'],x['hm'],'DFAN14A',x['p']) for x in B if x['nom'] and x['let']]
for j,d,hm,f,p in sorted(Y):
    x=dt.date.fromisoformat(d)
    if j in seen and (x-seen[j]).days<=365: continue
    seen[j]=x; ev.append((d,hm,f,j,p))
ev.sort(); k=lambda h:'before open' if h<'0930' else 'after close' if h>='1600' else 'during'
print('campaigns',len(ev),collections.Counter(e[2] for e in ev),collections.Counter(k(e[1]) for e in ev)); print(sorted(collections.Counter(e[0][:4] for e in ev).items())); json.dump(ev,open('ev.json','w'))
import random; random.seed(1)
for e in random.sample(ev,8):
    f=('ta/' if e[2]=='13D/A' else 'tx/')+e[4].split('/')[-1]; b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',open(f,errors='replace').read()))); m=re.search(r'.{0,120}(?:'+NOM+r').{0,100}',b,re.I); print(e[:3],m.group(0)[:330] if m else '')
