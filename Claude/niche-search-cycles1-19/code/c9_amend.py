import json, gzip, glob, datetime as dt, subprocess, time, os, collections
O='/home/claude/sec/toia/'; os.makedirs(O,exist_ok=True); T=[r for r in json.load(open('/home/claude/sec/toi_terms.json')) if r['priority']]; C={r['cik'] for r in T}; A=collections.defaultdict(dict)
for f in sorted(glob.glob('/home/claude/sec/idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.rstrip('\n').split('|')
        if len(p)==5 and p[2]=='SC TO-I/A' and int(p[0]) in C: A[int(p[0])][p[4]]=dt.date.fromisoformat(p[3])
UA=open('/home/claude/.secret/sec_ua').read().strip(); M={}
for r in T:
    d=dt.date.fromisoformat(r['filed']); L=sorted([(q,u) for u,q in A[r['cik']].items() if d<=q<=d+dt.timedelta(130)],key=lambda x:(x[0],x[1]))[-4:]; M[r['acc']]=[]
    for q,u in L:
        f=O+u.split('/')[-1]
        if not os.path.exists(f) or os.path.getsize(f)<300:
            for t in range(4):
                if subprocess.run(['curl','-s','-f','-m','60','-r','0-250000','-A',UA,'-o',f,'https://www.sec.gov/Archives/'+u]).returncode==0: break
                time.sleep(3*(t+1))
            time.sleep(.4)
        M[r['acc']].append((str(q),u.split('/')[-1]))
json.dump(M,open('/home/claude/sec/toia_map.json','w')); print('offers',len(T),'with amendments',sum(bool(v) for v in M.values()),'files',sum(len(v) for v in M.values()))
