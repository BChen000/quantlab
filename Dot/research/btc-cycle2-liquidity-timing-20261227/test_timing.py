from timing import evaluate,is_bps
def k(i,a=0):return (15*3600+i*300)*1000000+a
def fixture():
    return {k(i,a):(101,100,99,100) for i in range(25) for a in (0,250000)}
m=fixture(); buy=evaluate(m,"buy"); sell=evaluate(m,"sell")
assert buy["immediate"]==buy["timing"]==101 and sell["immediate"]==sell["timing"]==99
assert abs(is_bps(buy,"timing","buy",10,0)-110.1)<1e-9
assert abs(is_bps(sell,"timing","sell",10,0)-109.9)<1e-9
m=fixture();m[k(12)]=(103,100,99,100);assert evaluate(m,"buy")["delay_min"]==5
m=fixture();m[k(12,250000)]=(101,0.01,99,100);r=evaluate(m,"buy");assert r["immediate"] is None and r["delay_min"]==5
m=fixture();m[k(12)]=None;assert evaluate(m,"buy")["status"]=="missing_decision"
m=fixture()
for i in range(3):m[k(i)]=None
assert evaluate(m,"buy")["fallback"]
m=fixture()
for i in range(12,25):m[k(i,250000)]=None
assert evaluate(m,"buy")["timing"] is None
print("7 synthetic accounting and causal decision scenarios passed")
