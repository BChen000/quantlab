"""Mutants execute exclusively in fenced child; originals never modified."""
import os,subprocess,sys
from pathlib import Path
source=Path("passive.py").read_text()
mutants=[
("zero_queue","o.queue_ahead=self.native[\"buy\"][o.limit_ticks]","o.queue_ahead=0"),
("subtract_cancels","o.queue_ahead+=max(0,new-old)","o.queue_ahead=max(0,o.queue_ahead+new-old)"),
("ignore_new_priority","o.queue_ahead+=max(0,new-old)","o.queue_ahead+=0"),
("duplicate_print","self.seq!=before and ",""),
("same_exchange_entry","e.exchange_ns-e.uncertainty_ns<=o.rested_ns","e.exchange_ns-e.uncertainty_ns<o.rested_ns"),
("incorrect_aggressor","aggressor(e.venue,e.native_side)!=-1","False"),
("wrong_trade_price","e.trade_price_ticks!=o.limit_ticks","False"),
("cancel_on_request","o.cancel_ns=min(o.cancel_ns,self.now+self.cancel_latency)","o.cancel_ns=self.now"),
("cross_before_ack","o.cross_ns=self.now+self.response+self.latency","o.cross_ns=self.now"),
("no_cash_reserve","self.cash<o.requested*per_lot","False"),
("skip_stale_resting","expiry<=due and","False and"),
("ignore_snapshot","e.kind==\"snapshot\" or ",""),
("post_arrival_reprice","o.limit_ticks!=max(self.native[\"buy\"])","False"),
("zero_maker_fee","fee=(n*self.maker_fee+999999)//1000000","fee=0"),
("ignore_cross_snapshot",'o.status=="cross_pending" and e.kind=="snapshot"','False'),
("ignore_terminal_notional",' or o.notional!=sum(f["notional_atoms"] for f in o.fills)',""),
("no_active_response_mask","self._active() is not None:raise","False:raise"),
]
for name,a,b in mutants:
    assert source.count(a)==1,(name,source.count(a))
    code="import sys,types; m=types.ModuleType('passive');sys.modules['passive']=m;exec("+repr(source.replace(a,b))+",m.__dict__);import unittest,test_passive; unittest.main(module=test_passive,exit=True)"
    cwd=os.getcwd()
    cmd=["/usr/bin/sandbox-exec","-f","fence.sb","/opt/anaconda3/bin/python3.14","-B","-c",code]
    p=subprocess.run(cmd,env={"HOME":cwd,"TMPDIR":cwd,"PATH":"/usr/bin:/bin","LANG":"C"},capture_output=True,text=True)
    ok=p.returncode==1 and ("FAIL:" in p.stderr or "ERROR:" in p.stderr)
    print(name,"CAUGHT" if ok else f"NOT CAUGHT ({p.returncode})",flush=True)
    if not ok:print(p.stderr);sys.exit(1)
print(f"{len(mutants)}/{len(mutants)} mutants caught")
