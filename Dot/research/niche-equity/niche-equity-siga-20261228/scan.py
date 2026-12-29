import csv, re, json, datetime, collections, pathlib
D=pathlib.Path(__file__).parent
csv.field_size_limit(10_000_000)
pat=re.compile(r'\b(?:tpoxx|tecovirimat|siga\s+technologies|meridian\s+medical\s+technolog(?:y|ies))\b',re.I)
prod=re.compile(r'\b(?:tpoxx|tecovirimat|siga\s+technologies)\b',re.I)
cut='2022-12-31'
fields=['title','referenceNumber','amendmentNumber','solicitationNumber','contractNumber','publicationDate','contractAwardDate','amendmentDate','contractStartDate','contractEndDate','contractAmount','totalContractValue','contractCurrency','awardStatus','tenderStatus','instrumentType','amendmentType','noticeType','procurementMethod','supplierLegalName','endUserEntitiesName','noticeURL','tenderClosingDate']
terms=['title','supplierLegalName','awardDescription','tenderDescription']

def value(row,key):
 return next((v for k,v in row.items() if isinstance(k,str) and (k==key or k.startswith(key+'-')) and v), '')
def normalize(key): return re.sub(r'[^\w]','',key.upper())
def join_id(s): return normalize(s.rstrip('/A').strip()) if s else ''

def read(name,related=None):
 stats=collections.Counter(); matched=[]; ids=set()
 with (D/name).open(encoding='utf-8-sig',newline='') as f:
  for r in csv.DictReader(f):
   stats['rows']+=1
   if None in r: stats['extra_columns']+=1; continue
   date=value(r,'publicationDate')[:10]; amendment=value(r,'amendmentDate')[:10]
   if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date): stats['bad_publication_date']+=1;continue
   if date>cut: stats['after_cutoff_metadata_only']+=1;continue
   if amendment and amendment>cut: stats['later_amendment_metadata_only']+=1;continue
   text=' '.join(v or '' for k,v in r.items() if isinstance(k,str) and any(k==t or k.startswith(t+'-') for t in terms))
   idsrow={join_id(value(r,k)) for k in ('solicitationNumber','contractNumber')}-{''}
   if not (pat.search(text) or (related and idsrow&related)): continue
   stats['candidates']+=1; ids.update(idsrow)
   record={k:value(r,k) for k in fields}
   record['source_file']=name;record['classification_hint']='product' if prod.search(text) else 'partner_or_linked_control'
   record['description']=value(r,'awardDescription') or value(r,'tenderDescription')
   matched.append(record)
 return stats,matched,ids
names=('legacy_awards.csv','legacy_tenders.csv')
related=set()
for name in names:
 s,r,ids=read(name); related.update(ids)
a=[]
for name in names:
 s,r,_=read(name,related); print(name,json.dumps(s)); a.extend(r)
(D/'census.json').write_text(json.dumps(a,indent=2,ensure_ascii=False))
for r in a:
 print(' | '.join(r[k] for k in ('source_file','classification_hint','publicationDate','amendmentDate','awardStatus','tenderStatus','solicitationNumber','contractNumber','title','supplierLegalName','contractAmount','contractCurrency')))
