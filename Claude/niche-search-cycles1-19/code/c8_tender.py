import sys; sys.path.insert(0,'code'); import c7_run as R, gzip, glob, datetime as dt, subprocess, time, re, json, os, html
O='/home/claude/sec/toi/'; os.makedirs(O,exist_ok=True); L={}
for f in sorted(glob.glob('/home/claude/sec/idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.rstrip('\n').split('|')
        if len(p)==5 and p[2]=='SC TO-I': L.setdefault(p[4].split('/')[-1],[]).append((int(p[0]),p[1],dt.date.fromisoformat(p[3]),p[4]))
C=[]
for a,v in L.items():
    for c,nm,d,u in v:
        if d>=dt.date(2012,5,1) and R.tick(c,d) is not None: C.append((a,c,nm,d,u)); break
print('SC TO-I filings',len(L),'by listed companies',len(C),flush=True); UA=open('/home/claude/.secret/sec_ua').read().strip()
for a,c,nm,d,u in C:
    f=O+a.replace('/','_')
    if os.path.exists(f) and os.path.getsize(f)>500: continue
    for t in range(4):
        r=subprocess.run(['curl','-s','-f','-m','60','-r','0-400000','-A',UA,'-o',f,'https://www.sec.gov/Archives/'+u]).returncode
        if r==0: break
        time.sleep(3*(t+1))
    time.sleep(.4)
ev=[];K={}
for a,c,nm,d,u in C:
    f=O+a.replace('/','_')
    if not os.path.exists(f): K['missing']=K.get('missing',0)+1; continue
    t=html.unescape(re.sub(r'<[^>]+>',' ',open(f,encoding='latin1').read())); t=re.sub(r'\s+',' ',t)[:120000]; h=t[:9000].lower(); m=re.search(r'\(title of class of securities\)',h); ti=h[max(0,m.start()-500):m.start()] if m else h[:5000]
    if re.search(r'option|warrant|\bnotes?\b|preferred|debenture|restricted stock unit|limited partnership|units of|beneficial interest',ti) or re.search(r'exchange (offer|program)|eligible options',h[:6000]): k='options, warrants, notes, preferred or fund'
    elif re.search(r'common (stock|share)|ordinary share|capital stock|class a',ti) and re.search(r'(purchase|tender).{0,200}(cash|per share)',t[:60000].lower()): k='common stock for cash'; ev.append((c,str(d),nm))
    else: k='unclear, dropped'
    K[k]=K.get(k,0)+1
print(K); json.dump(ev,open('/home/claude/sec/toi_events.json','w')); print(ev[:6],len(ev))
