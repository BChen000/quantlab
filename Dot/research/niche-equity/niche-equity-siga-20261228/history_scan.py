import csv,re,json,pathlib,collections
D=pathlib.Path(__file__).parent; pat=re.compile(r'tpoxx|tecovirimat|siga\s+technologies|meridian\s+medical\s+technolog',re.I)
known=['W6369-20A045','W6369-20-A046','W6369-20A046','H1020-203092','W6369-23A004']
keep=['contract-number','amendment_number','award_date','expiry-date','contract-value','gsin-description_en','supplier-standardized-name','date-file-published','end-user-entity_en']
rows=[]
for f in sorted(D.glob('history-*.csv')):
 count=0
 with f.open(encoding='utf-8-sig',newline='') as fh:
  for r in csv.DictReader(fh):
   count+=1
   if not r['award_date'][:10] <= '2022-12-31':continue
   identity=' '.join(r.get(k,'') for k in ('supplier-standardized-name','supplier-operating-name','supplier-legal-name','gsin-description_en','gsin-description_fr'))
   if pat.search(identity) or any(k in r['contract-number'] for k in known):
    rec={k:r.get(k) for k in keep};rec['source_file']=f.name;rows.append(rec)
 print(f.name,count)
(D/'legacy_contract_history_matched.json').write_text(json.dumps(rows,indent=2));print('match count',len(rows));
for r in rows:print(' | '.join(str(r[k]) for k in keep))
