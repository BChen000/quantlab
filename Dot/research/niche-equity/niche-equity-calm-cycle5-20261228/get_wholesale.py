from urllib.request import Request,urlopen
from urllib.parse import urljoin,urlparse
from urllib.error import HTTPError
from datetime import date,timedelta
from pathlib import Path
import re,time,csv,json,hashlib
ROOT='https://esmis.nal.usda.gov'
base=ROOT+'/publication/shell-eggs-national-shell-egg-index-price-report-pdf/'
p=Path('wholesale');p.mkdir(exist_ok=True)
def fetch(u):
    assert urlparse(u).scheme=='https' and urlparse(u).hostname=='esmis.nal.usda.gov'
    with urlopen(Request(u,headers={'User-Agent':'QuantLab research dated source verification'}),timeout=8) as r:
        assert urlparse(r.url).hostname=='esmis.nal.usda.gov'
        return r.read(3_000_000),r.status
rows=[]
for r in csv.DictReader(open('calm_inputs.csv')):
    cutoff=date.fromisoformat(r['usda_release'])
    result={'observation':r['observation'],'cutoff':str(cutoff),'attempts':[]}
    for offset in range(4):
        d=cutoff-timedelta(days=offset);assert d.year<2023
        u=base+str(d)
        try:
            b,status=fetch(u);s=b.decode()
            date_text=f'{d.strftime("%b")} {d.day:02d} {d.year}'
            assert date_text in s or f'{d.strftime("%b")} {d.day} {d.year}' in s,'date not present'
            files=[x for x in re.findall('href="([^"]+)"',s) if x.upper().endswith('PYDSEINDEX.PDF')]
            assert len(files)==1,files
            pdfurl=urljoin(ROOT,files[0]);pdf,code=fetch(pdfurl);assert pdf.startswith(b'%PDF-')
            dest=p/f'{d}.pdf';dest.write_bytes(pdf)
            result.update({'chosen':str(d),'landing':u,'pdfurl':pdfurl,'sha256':hashlib.sha256(pdf).hexdigest(),'bytes':len(pdf),'file':str(dest)})
            result['attempts'].append({'date':str(d),'status':200});break
        except Exception as e:
            result['attempts'].append({'date':str(d),'error':str(e)})
        time.sleep(.3)
    rows.append(result);Path('wholesale_acquisition.json').write_text(json.dumps(rows,indent=2))
    print(result['observation'],result.get('chosen'),result['attempts'],flush=True);time.sleep(.4)
