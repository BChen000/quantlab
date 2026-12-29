"""Test planted defects only in temporary synthetic code copies, with fenced child."""
from pathlib import Path
import tempfile, subprocess, sys, os
root=Path(__file__).resolve().parent
source=(root/"replay.py").read_text()
test=(root/"test_replay.py").read_text()
cases=[
 ("invert Coinbase side",'{"buy":-1,"sell":1} if venue=="coinbase"','{"buy":1,"sell":-1} if venue=="coinbase"',"test_sides_and_zero"),
 ("ignore sequence gap","e.prev!=self.seq or e.seq!=self.seq+1 or not self.valid","not self.valid","test_book_sequence_and_recovery"),
 ("refresh stale exchange event at receipt","self.last_book=e.exchange_ns-e.uncertainty_ns","self.last_book=self.now","test_late_exchange_book_not_fresh_at_receipt"),
 ("consume same liquidity twice","book[p]-=q","book[p]-=0","test_depth_disappears_and_shared_liquidity"),
 ("omit fees","return (notional*self.instrument.fee_ppm+999999)//1000000","return 0","test_self_financing_exact_reference"),
 ("premature order","self.now+self.latency)","self.now+1)","test_stale_and_latency"),
 ("allow passive touched order","elif kind!=\"market\":","elif False:","test_passive_cancel_response"),
 ("hide terminal residual",'"residual_lots":self.held','"residual_lots":0',"test_residual_terminal"),
 ("permit overdraw","if n+self._fee(n)<=self.cash:lo=m","if n<=self.cash+100000:lo=m","test_cash_insufficient_and_no_short"),
 ("allow incomplete post-gap flow window","if self.coverage_start is None or self.now-window_ns<self.coverage_start:","if False:","test_gap_resets_feature_coverage"),
 ("fill quote after trade without book update","return self.valid and not self.needs_book_update and","return self.valid and","test_trade_without_book_delta_blocks_arrival"),
 ("remove decision price band","if (o.side==\"buy\" and p*10_000>o.decision_price_ticks*(10_000+o.band_bps)) or (o.side==\"sell\" and p*10_000<o.decision_price_ticks*(10_000-o.band_bps)):","if False:","test_decision_band_and_level_cap"),
 ("ignore displayed-level cap","cap=q*self.level_ppm//1_000_000","cap=q","test_decision_band_and_level_cap"),
 ("unobserved account response","if any(o.response_ns is not None and o.response_ns>self.now for o in self.orders):","if False:","test_passive_cancel_response"),
]
all_ok=True
for name,old,new,method in cases:
    assert old in source,name
    with tempfile.TemporaryDirectory(prefix="mutant-",dir=root) as d:
        p=Path(d);(p/"replay.py").write_text(source.replace(old,new,1));(p/"test_replay.py").write_text(test)
        r=subprocess.run(["/usr/bin/sandbox-exec","-f",str(root/"fence.sb"),"/opt/anaconda3/bin/python3.14","-B","test_replay.py","Tests."+method],
                         cwd=d,env={"HOME":d,"TMPDIR":d,"PATH":"/usr/bin:/bin","LANG":"C"},capture_output=True,text=True)
        caught=r.returncode==1 and "FAILED (" in r.stderr
        print(name,"CAUGHT" if caught else "NOT CAUGHT","exit",r.returncode)
        if not caught:print(r.stdout,r.stderr)
        all_ok &= caught
print("ALL_PLANTED_DEFECTS_CAUGHT",all_ok,len(cases))
sys.exit(0 if all_ok else 1)
