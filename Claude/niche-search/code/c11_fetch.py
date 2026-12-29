import gzip, glob, os, subprocess, time, datetime as dt, json
O='/home/claude/sec/tot/'; os.makedirs(O,exist_ok=True); L={}
for f in sorted(glob.glob('/home/claude/sec/idx/*.gz')):
    for l in gzip.open(f,'rt',encoding='latin1'):
        p=l.rstrip('\n').split('|')
        if len(p)==5 and p[2]=='SC TO-T' and '2012-01-01'<=p[3]<='2022-06-30': L.setdefault(p[4].split('/')[-1],(p[3],p[4],[]))[2].append((int(p[0]),p[1]))
json.dump(L,open('/home/claude/sec/tot_index.json','w')); print(len(L),flush=True); UA=open('/home/claude/.secret/sec_ua').read().strip()
for a,(d,u,c) in L.items():
    if os.path.exists(O+a) and os.path.getsize(O+a)>1000: continue
    for t in range(4):
        if subprocess.run(['curl','-s','-f','-m','60','-r','0-300000','-A',UA,'-o',O+a,'https://www.sec.gov/Archives/'+u]).returncode==0: break
        time.sleep(3*(t+1))
    time.sleep(.25)
print('DONE',len(os.listdir(O)))
