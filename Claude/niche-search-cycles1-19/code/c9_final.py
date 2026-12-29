import json, re, html, datetime as dt
O='/home/claude/sec/toia/'; T=[r for r in json.load(open('/home/claude/sec/toi_terms.json')) if r['priority']]; M=json.load(open('/home/claude/sec/toia_map.json')); N=r'\$\s?(\d{1,4}(?:,\d{3})?(?:\.\d{1,4})?)'
def text(a): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',open(O+a,encoding='latin1').read())).replace('\xa0',' '))
P=[r'(?:accepted|accept|purchase[ds]?|acquired?|buy|bought).{0,400}?(?:at|for) (?:a |the )?(?:final |clearing |cash |per share )*(?:purchase )?(?:price|cost)? ?(?:of |equal to )?'+N+r' (?:net )?(?:per|a|for each) share',r'(?:final |clearing )(?:cash )?purchase price (?:of|was|is|will be|has been).{0,60}?'+N,r'purchase price (?:of|was|is|has been).{0,30}?'+N+r' (?:net )?per share',r'at (?:a price of )?'+N+r' per share']
out=[]
for r in T:
    f=None;src=None;wd=None;snip=''
    for q,a in M[r['acc']][::-1]:
        t=text(a)
        if re.search(r'(terminat|withdr[ae]w|cancel).{0,60}(tender offer|the offer)|(tender offer|the offer).{0,60}(has been|was|is being|were) (terminated|withdrawn|cancell?ed)',t,re.I) and not re.search(r'final results|preliminary results|accepted for (purchase|payment)|has accepted',t,re.I): wd=wd or a
        if re.search(r'final results|accepted for (purchase|payment)|has accepted|preliminary results|results of (its|the)',t,re.I) or r is None:
            m=re.search(r'(final results|accepted for (purchase|payment)|has accepted|preliminary results|results of (its|the))',t,re.I); w=t[max(0,m.start()-400):m.start()+5000]
            for p in P:
                g=re.search(p,w,re.I)
                if g: f=float(g.group(g.lastindex).replace(',','')); src=a; snip=w[max(0,g.end()-170):g.end()+25]; break
            if f: break
    lo,hi=(r['lo'],r['hi']) if r['hi'] else (r['fixed'],r['fixed'])
    odd=f is None or lo is None or not (min(lo,hi)*.995<=f<=max(lo,hi)*1.005) or lo>hi or hi>3*lo
    out.append(dict(r,final=f,final_src=src,final_date=next((q for q,a in M[r['acc']] if a==src),None),withdrawn=wd if f is None else None,check=odd,snip=snip))
json.dump(out,open('/home/claude/sec/toi_final.json','w'),indent=1); print('final found',sum(o['final'] is not None for o in out),'withdrawn',sum(bool(o['withdrawn']) for o in out),'to read by hand',sum(o['check'] for o in out))
for o in out:
    if o['check']: print(o['acc'],o['name'][:26],o['filed'],'lo',o['lo'],'hi',o['hi'],'fixed',o['fixed'],'final',o['final'],'wd' if o['withdrawn'] else '','|',o['snip'][-150:])
