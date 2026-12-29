from study import *
rows=collections.defaultdict(list)
for r in (json.loads(l) for l in Path("acquisition.jsonl").read_text().splitlines()):
 if r["kind"]!="trades":continue
 date=r["day"];q=next(x for x in (json.loads(l) for l in Path("acquisition.jsonl").read_text().splitlines()) if x["day"]==date and x["kind"]=="quotes")
 d,tt,tr,_=load(r);_,qt,qr,_=load(q);bar=closes(d,tt,tr)
 for label,band in (("plain",False),("band",True)):
  rows[label].append(ma(d,bar,qt,qr,D("2.5"),D(0),band))
 for shift in (0,300):rows["qh"+str(shift)].extend(qh(d,qt,qr,D("2.5"),D(0),shift))
out={}
for k,v in rows.items():
 c=[x["return_bps"] for x in v if x["return_bps"] is not None and x.get("buy_fills",0)]
 no_entry=sum(x.get("buy_fills",0)==0 for x in v)
 out[k]={"traded_complete":len(c),"no_entry":no_entry,"traded_complete_mean_bps":statistics.fmean(c) if c else None,"invalid_residual":sum(x["return_bps"] is None for x in v)}
print(json.dumps(out,indent=2,sort_keys=True))
