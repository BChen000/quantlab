import subprocess,gzip,re,os,time,collections
UA=open('sec_contact.txt').read().strip(); out=[]
for y in range(2012,2023):
    for q in range(1,5):
        f=f'ix_{y}{q}.gz'
        if not os.path.exists(f) or os.path.getsize(f)<1e5:
            subprocess.run(['curl','-s','-A',UA,'-o',f,f'https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.gz']); time.sleep(.2)
        for l in gzip.open(f,'rt',errors='replace'):
            m=re.match(r'^(RW|RW WD|DFAN14A|SC 13D|SC 13D/A|PREC14A|PREN14A|424B5|424B3|424B2|S-1|S-3|FWP)\s{2,}(.*?)\s{2,}(\d+)\s+(\d{4}-\d\d-\d\d)\s+(\S+)',l)
            if m: out.append('\t'.join(m.groups()))
open('forms.tsv','w').write('\n'.join(out)); print(len(out),collections.Counter(x.split('\t')[0] for x in out))
