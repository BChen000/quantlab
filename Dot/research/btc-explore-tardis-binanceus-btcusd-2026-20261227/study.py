from pathlib import Path
import sys,json,csv,gzip,hashlib,math,bisect,datetime,statistics,collections
from decimal import Decimal as D
U=10**6; WINDOW=600*U; INIT=D(1000)
FEE=(D("2.5"),D(5),D(10)); STRESS=(D(0),D(2))
def load(row):
    path=Path("data")/(row["day"]+"-"+row["kind"]+".csv.gz")
    assert hashlib.sha256(path.read_bytes()).hexdigest()==row["sha256"]
    day=int(datetime.datetime.fromisoformat(row["day"]).replace(tzinfo=datetime.timezone.utc).timestamp())*U
    kind=row["kind"];quotes=kind=="quotes"
    header=["exchange","symbol","timestamp","local_timestamp",*(["ask_amount","ask_price","bid_price","bid_amount"] if quotes else ["id","side","price","amount"])]
    times=[];records=[];counts=collections.Counter()
    with gzip.open(path,"rt",newline="") as f:
        rd=csv.DictReader(f)
        if rd.fieldnames is None:return day,[],[],{"empty":1}
        if rd.fieldnames!=header:raise ValueError("header mismatch")
        for x in rd:
            r,e=int(x["local_timestamp"]),int(x["timestamp"])
            if x["exchange"]!="binance-us" or x["symbol"]!="BTCUSD" or not day<=r<day+86400*U or (times and r<times[-1]):raise ValueError("identity/receipt invalid")
            counts["rows"]+=1
            times.append(r)
            fields=header[-4:] if quotes else ["price","amount"]
            try:
                vals=tuple(D(x[k]) for k in fields)
                if not all(a.is_finite() and a>0 for a in vals):raise ValueError("invalid numeric")
                if quotes and vals[2]>=vals[1]:raise ValueError("locked/crossed quote")
                if e>r:counts["future_exchange"]+=1;raise ValueError("clock discordance")
                records.append((e,*vals))
            except (ValueError,ArithmeticError):
                counts["invalid_rows"]+=1;records.append(None)
    counts["tied_receipt_rows"]=sum((i and t==times[i-1]) or (i+1<len(times) and t==times[i+1]) for i,t in enumerate(times))
    return day,times,records,dict(counts)
def unique(times,i):
    return (i==0 or times[i-1]!=times[i]) and (i+1==len(times) or times[i+1]!=times[i])
def closes(day,times,records):
    out=[None]*144
    for i,r in enumerate(times):
        row=records[i]
        if not row or not unique(times,i):continue
        k=(r-day)//WINDOW
        if (row[0]-day)//WINDOW==k:out[k]=row[1]
    return out
def quote(t,times,records):
    target=t+250000
    i=bisect.bisect_left(times,target)-1
    if i<0:return None,"missing_quote"
    if target-times[i]>U:return None,"stale_quote"
    if not unique(times,i):return None,"ambiguous_quote"
    row=records[i]
    if not row:return None,"invalid_quote"
    if target-row[0]>U:return None,"stale_quote"
    return row,"ok"
class Account:
    def __init__(self,fee,stress):
        self.cash=INIT;self.held=D(0);self.fee=fee/10000;self.stress=stress/10000
        self.c=collections.Counter();self.notional=D(0);self.fees=D(0)
    def execute(self,t,side,times,records):
        self.c["attempts"]+=1
        row,reason=quote(t,times,records)
        if not row:self.c[reason]+=1;self.c["unfilled"]+=1;return
        _,aq,ask,bid,bq=row
        price=ask*(1+self.stress) if side=="buy" else bid*(1-self.stress)
        want=self.cash/(price*(1+self.fee)) if side=="buy" else self.held
        qty=min(want,(aq if side=="buy" else bq)/10)
        if qty<=0:self.c["unfilled"]+=1;return
        n=qty*price;fee=n*self.fee
        if side=="buy":
            self.cash=self.cash-n-fee if qty<want else D(0);self.held+=qty
        else:
            self.cash+=n-fee;self.held-=qty
        self.notional+=n;self.fees+=fee;self.c["partial" if qty<want else "full"]+=1
        self.c["buy_fills" if side=="buy" else "sell_fills"]+=1
        assert self.cash>=0 and self.held>=0
    def report(self):
        return dict(self.c,return_bps=float((self.cash/INIT-1)*10000) if self.held==0 else None,residual_lots=float(self.held),turnover=float(self.notional/INIT),fees_atoms=float(self.fees))
def ma(day,tc,qt,qr,fee,stress,band):
    a=Account(fee,stress);target=False
    for k in range(24,143):
        a.c["decisions"]+=1
        window=tc[k-24:k]
        if any(p is None for p in window):a.c["missing_signal"]+=1;continue
        ratio=sum(window[-6:])*4/sum(window)
        target=(ratio>1) if not band else True if ratio>D("1.005") else False if ratio<D(".995") else target
        if target and a.cash>0:a.execute(day+k*WINDOW,"buy",qt,qr)
        elif not target and a.held>0:a.execute(day+k*WINDOW,"sell",qt,qr)
        else:a.c["idle"]+=1
    if a.held>0:a.execute(day+143*WINDOW,"sell",qt,qr)
    return a.report()
def qh(day,qt,qr,fee,stress,shift):
    rows=[]
    for k in range(96):
        t=day+(900*k+shift)*U
        a=Account(fee,stress);a.execute(t,"buy",qt,qr)
        if a.held>0:a.execute(t+60*U,"sell",qt,qr)
        rows.append(a.report())
    return rows
def summary(rows,planned):
    known=[r["return_bps"] for r in rows if r["return_bps"] is not None]
    c=collections.Counter()
    for r in rows:
        for k,v in r.items():
            if k not in ("return_bps","residual_lots","turnover","fees_atoms"):c[k]+=v
    return dict(c,planned=planned,observed=len(rows),complete=len(known),invalid_residual=len(rows)-len(known),missing=planned-len(rows),
        full_mean_bps=statistics.fmean(known) if len(known)==planned else None,
        conditional_complete_mean_bps=statistics.fmean(known) if known else None,
        positive_complete=sum(x>0 for x in known),turnover=sum(x["turnover"] for x in rows),fee_usd=sum(x["fees_atoms"] for x in rows),residual_lots=sum(x["residual_lots"] for x in rows))
def run():
    meta={(x["day"],x["kind"]):x for x in (json.loads(l) for l in Path("acquisition.jsonl").read_text().splitlines()) if x["status"]==200}
    result=collections.defaultdict(list); coverage={};errors={}
    for m in range(5,13):
        date=f"2026-{m:02}-01"
        try:
            day,tt,tr,tc=load(meta[(date,"trades")]);_,qt,qr,qc=load(meta[(date,"quotes")])
            coverage[date]={"trades":tc,"quotes":qc}
            if not tt or not qt:raise ValueError("empty data")
        except (KeyError,ValueError,OSError,AssertionError) as e:
            errors[date]=str(e);continue
        bars=closes(day,tt,tr)
        for fee in FEE:
            for stress in STRESS:
                for name,band in (("plain",False),("band",True)):
                    result[f"{name}_fee{fee}_stress{stress}"].append(ma(day,bars,qt,qr,fee,stress,band))
                for shift in (0,300):
                    result[f"qh{shift}_fee{fee}_stress{stress}"].extend(qh(day,qt,qr,fee,stress,shift))
    out={"coverage":coverage,"errors":errors,"results":{k:summary(rows,768 if k.startswith("qh") else 8) for k,rows in result.items()},
         "scope":"exploratory quote-based hypothetical fills only, not historical fee proof or live execution"}
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":run()
