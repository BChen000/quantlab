import json,subprocess,os,re,time,html
UA=open('sec_contact.txt').read().strip(); c=json.load(open('cand.json')); os.makedirs('tx',exist_ok=True)
P=[x[3] for x in c['rw']]+[x[2] for x in c['act'] if x[5]]
for p in P:
    f='tx/'+p.split('/')[-1]
    if not os.path.exists(f) or os.path.getsize(f)<300: subprocess.run(['curl','-s','-m','40','--max-filesize','30000000','-A',UA,'-o',f,'https://www.sec.gov/Archives/'+p]); time.sleep(.12)
print(len(P),sum(os.path.getsize('tx/'+p.split('/')[-1])>300 for p in P if os.path.exists('tx/'+p.split('/')[-1])))
