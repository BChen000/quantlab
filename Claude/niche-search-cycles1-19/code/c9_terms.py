import re, json, html, glob, gzip, os, sys, collections
O='/home/claude/sec/toi/'; ev={(a[0],a[1]):a[2] for a in json.load(open('/home/claude/sec/toi_events.json'))}; acc={}
for f in sorted(glob.glob('/home/claude/sec/idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.rstrip('\n').split('|')
        if len(p)==5 and p[2]=='SC TO-I' and (int(p[0]),p[3]) in ev: acc[(int(p[0]),p[3])]=p[4].split('/')[-1]
def text(a): t=html.unescape(re.sub(r'<[^>]+>',' ',open(O+a,encoding='latin1').read())); return re.sub(r'\s+',' ',t.replace('\xa0',' '))
N=r'\$\s?(\d{1,4}(?:,\d{3})?(?:\.\d{1,4})?)'; R=[]
for k,a in acc.items():
    t=text(a); lo=hi=fx=None
    m=re.search(r'(?:not |no )?(?:greater|more|higher) than '+N+r'.{0,60}?(?:nor|and not|or|not|and no|and) (?:less|lower) than '+N,t)
    if m: hi,lo=[float(x.replace(',','')) for x in m.groups()]
    else:
        m=re.search(r'(?:not |no )?(?:less|lower) than '+N+r'.{0,60}?(?:nor|and not|or|not|and no|and) (?:greater|more|higher) than '+N,t)
        if m: lo,hi=[float(x.replace(',','')) for x in m.groups()]
        else:
            m=re.search(r'(?:at a |for a |a )?(?:cash |fixed )?(?:purchase |tender |offer )?price (?:of|equal to) '+N+r' (?:net )?(?:per|for each) share',t,re.I) or re.search(r'at '+N+r' (?:net )?per share',t,re.I) or re.search(N+r' per share,? (?:net )?(?:to the seller )?in cash',t,re.I)
            if m: fx=float(m.group(1).replace(',',''))
    od=bool(re.search(r'odd[\s-]lots?',t,re.I)); pr=bool(re.search(r'(first|priority|prior to|before).{0,250}odd[\s-]lot|odd[\s-]lot.{0,300}(first|priority|not be subject to proration|without proration)',t,re.I)); ex=re.search(r'(?:expire|expiration).{0,200}?((?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}, 20\d\d)',t,re.I)
    R.append(dict(cik=k[0],filed=k[1],name=ev[k],acc=a,lo=lo,hi=hi,fixed=fx,odd=od,priority=pr,expires=ex.group(1) if ex else None,length=len(t)))
json.dump(R,open('/home/claude/sec/toi_terms.json','w'),indent=1); print(len(R),'odd lot words',sum(r['odd'] for r in R),'priority',sum(r['priority'] for r in R),'range',sum(r['hi'] is not None for r in R),'fixed',sum(r['fixed'] is not None for r in R),'no price',sum(r['hi'] is None and r['fixed'] is None for r in R),'by year',sorted(collections.Counter(r['filed'][:4] for r in R if r['priority']).items()))
for r in R[::9]: print({k:r[k] for k in ('name','filed','lo','hi','fixed','priority','expires')})
