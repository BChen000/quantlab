import csv,re,json,pathlib
D=pathlib.Path(__file__).parent
csv.field_size_limit(10_000_000)
# Matching limited to identity fields, never copy amounts/descriptions from excluded rows.
pat=re.compile(r'tpoxx|tecovirimat|siga\s+technologies|meridian\s+medical\s+technolog',re.I)
ids={'W6369-20A045','H1020-203092','W6369-20-A046','W6369-23A004'}
ret=[]
for fn in ('legacy_awards.csv','legacy_tenders.csv'):
 with open(D/fn,encoding='utf-8-sig',newline='') as f:
  for r in csv.DictReader(f):
   d=r.get('publicationDate-datePublication','')[:10]; a=r.get('amendmentDate-dateModification','')[:10]
   if not(d<='2022-12-31' and a>'2022-12-31'):continue
   keys=('solicitationNumber-numeroSollicitation','contractNumber-numeroContrat')
   identity=' '.join(r.get(k,'') for k in ('title-titre-eng','title-titre-fra','supplierLegalName-nomLegalFournisseur-eng','supplierLegalName-nomLegalFournisseur-fra'))
   if pat.search(identity) or any(v and z in v for z in ids for v in [r.get(k,'') for k in keys]):
    ret.append({'file':fn,'publication':d,'amendment_after_cutoff':True,'solicitation':r.get(keys[0]),'contract':r.get(keys[1]),'exclusion':'latest amendment after cutoff; economic payload deliberately not read'})
(D/'excluded_later_amendments_metadata_only.json').write_text(json.dumps(ret,indent=2));print(json.dumps(ret,indent=2))
