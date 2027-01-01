import json,re,html,collections
c=json.load(open('cand.json')); cnt=collections.Counter(); out=[]
def text(p):
    t=open('tx/'+p.split('/')[-1],errors='replace').read(); a=re.search(r'<ACCEPTANCE-DATETIME>(\d{14})',t); b=t.split('<TEXT>',1)[-1]; b=re.sub(r'<[^>]+>',' ',b); return (a.group(1) if a else None),re.sub(r'\s+',' ',html.unescape(b)),t
for nm,cik,d,p,i,j in c['rw']:
    a,b,t=text(p); cnt['rw']+=1
    mk=bool(re.search(r'market condition|conditions in the (?:public|capital|securities|equity)|unfavorable|current market|prevailing market|public capital markets',b,re.I)); ns=bool(re.search(r'no (?:shares|securities)|not (?:been )?(?:sold|issued)|none of the',b,re.I)); fm=re.search(r'Form\s*(S-\d+|F-\d+|SB-2|10)',b); fn=re.search(r'333-\s?\d{5,6}',b)
    resale=bool(re.search(r'resale|selling (?:stock|share|security)holder',b,re.I)); alt=bool(re.search(r'private|alternative|other financing|new registration|replace|successor|another registration',b,re.I)); merg=bool(re.search(r'merger|acquisition|exchange offer|debt|notes|preferred|units|warrants',b,re.I))
    cnt['market']+=mk; cnt['form '+(fm.group(1) if fm else '?')]+=1; cnt['mk+S-1/S-3 no resale']+=mk and not resale
    out.append(dict(nm=nm,cik=cik,d=d,p=p,i=i,j=j,acc=a,mk=mk,ns=ns,form=fm.group(1) if fm else None,file=fn.group(0) if fn else None,resale=resale,alt=alt,other=merg,body=b[:1800]))
json.dump(out,open('rw.json','w')); print(cnt); K=[x for x in out if x['mk']]; print(len(K))
for x in K: print(x['d'],x['acc'][8:12] if x['acc'] else None,x['nm'][:32],x['form'],x['file'],'resale' if x['resale'] else '','alt' if x['alt'] else '','| ',re.search(r'.{0,170}(?:market condition|conditions in the|unfavorable|current market|prevailing market|public capital markets).{0,90}',x['body'],re.I).group(0) if re.search(r'market condition|conditions in the|unfavorable|current market|prevailing market|public capital markets',x['body'],re.I) else '')
