import json,re,html,collections,subprocess,os,time,datetime as dt
from concurrent.futures import ThreadPoolExecutor
UA=open('sec_contact.txt').read().strip(); A=json.load(open('am.json')); os.makedirs('ta',exist_ok=True)
def g(o):
    f='ta/'+o[2].split('/')[-1]
    if not os.path.exists(f) or os.path.getsize(f)<300:
        t=time.time(); subprocess.run(['curl','-s','-m','40','--max-filesize','20000000','-A',UA,'-o',f,'https://www.sec.gov/Archives/'+o[2]]); time.sleep(max(0,.75-(time.time()-t)))
with ThreadPoolExecutor(6) as e: list(e.map(g,A))
print(sum(os.path.exists('ta/'+o[2].split('/')[-1]) and os.path.getsize('ta/'+o[2].split('/')[-1])>300 for o in A),len(A))
