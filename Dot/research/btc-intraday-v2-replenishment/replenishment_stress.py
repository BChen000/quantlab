"""Synthetic conditional-feature experiment; no market observations.
Generated high-refill flag, stall, price/volume controls, cost uncertainty. This only verifies
the prospective comparison and economics, not actual BTC A-FLOW prediction.
"""
from random import Random
from statistics import mean
from replenishment_fixture import Match,Window,refill_feature
from math import isclose

def simulate(seed,planted_gross,fee_bp=80,days=90,attempts_per_day=288):
    rng=Random(seed); placebo=Random(seed+1); day_rows=[]
    for day in range(days):
        pnl0=pnl1=pnl2=pnl3=0.0; n0=n1=n2=n3=0
        common=rng.gauss(0,5)
        for j in range(attempts_per_day):
            # Same exogenous decision grid across baseline and variants; all in denominator.
            stall=rng.random()<.10
            high=(rng.random()<.5)
            after=20 if high else 10
            feature=refill_feature(Window(10,100,10000,((9990,20),),
                (Match(1,"fixture",20,25,9990,20,10,after),)))
            # 1.0 high fill ratio, 0 low; fixed threshold not optimized.
            qualified=feature["replenish_fraction"]>=.5
            assert qualified==high
            # Planted alpha only when both conditions true. Identical outcomes for all comparisons.
            gross=common+rng.gauss(0,25)+(planted_gross if stall and high else 0)
            # Fixed all-fill thought experiment, fee/spread exactly once; not passive fill simulation.
            c=2/1e4;f=fee_bp/1e4
            net=1e4*((1+gross/1e4)*(1-c)*(1-f)/((1+c)*(1+f))-1)
            random_selection=placebo.random()<.5
            if stall:pnl0+=net;n0+=1
            if stall and random_selection:pnl3+=net;n3+=1
            if stall and qualified:pnl1+=net;n1+=1
            if stall and not qualified:pnl2+=net;n2+=1
        assert n1+n2==n0 and isclose(pnl1+pnl2,pnl0,rel_tol=1e-10,abs_tol=1e-8)
        day_rows.append((pnl0/attempts_per_day,pnl1/attempts_per_day,pnl2/attempts_per_day,n0,n1,n2,pnl3/attempts_per_day,n3))
    return {"gross_planted_bp":planted_gross,"fee_each_leg_bp":fee_bp,
            "all_attempts":days*attempts_per_day,"baseline_filled":sum(x[3] for x in day_rows),
            "augmented_filled":sum(x[4] for x in day_rows),
            "baseline_net_bp_per_grid":mean(x[0] for x in day_rows),
            "augmented_net_bp_per_grid":mean(x[1] for x in day_rows),
            "incremental_net_bp_grid":mean(x[1]-x[0] for x in day_rows),
            "low_refill_net_bp_grid":mean(x[2] for x in day_rows),
            "precommitted_random_half_net_bp_grid":mean(x[6] for x in day_rows),
            "random_half_filled":sum(x[7] for x in day_rows),
            "increment_vs_random_half_bp_grid":mean(x[1]-x[6] for x in day_rows),
            "scope":"synthetic, assumed all-fill; not real A-FLOW or economic evidence"}
if __name__=="__main__":
    import json
    results=[simulate(26122027,alpha) for alpha in (0,25,200)]
    assert results[0]["augmented_net_bp_per_grid"]<0
    assert results[1]["augmented_net_bp_per_grid"]<0
    # The positive-control scenario should produce a positive augmented net; baseline incurs extra costly entries.
    assert results[2]["augmented_net_bp_per_grid"]>0 and results[2]["baseline_net_bp_per_grid"]<0
    print(json.dumps(results,indent=2))
