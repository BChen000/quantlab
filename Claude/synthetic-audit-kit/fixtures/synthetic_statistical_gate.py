"""Synthetic-only statistical gate fixtures; no file reader, live connection or market input."""
from dataclasses import dataclass
from math import isfinite
from random import Random
from statistics import mean
import unittest

@dataclass(frozen=True)
class Span:
    start: int
    decision: int
    end: int

def eligible(span, lo, hi):
    # Strict boundary: information and future label/pending order must remain inside split.
    return type(span) is Span and all(type(x) is int for x in (span.start,span.decision,span.end,lo,hi)) and lo<=span.start<=span.decision<span.end<hi

def strict_split(train, validation, test, cut1, cut2, final, embargo):
    if not all(type(x) is int for x in (cut1,cut2,final,embargo)) or embargo<0 or not 0<cut1<cut2<final:
        raise ValueError("invalid split")
    return ([s for s in train if eligible(s,0,cut1)],
            [s for s in validation if eligible(s,cut1+embargo,cut2)],
            [s for s in test if eligible(s,cut2+embargo,final)])

def holdem(pvalues):
    if not pvalues or any(type(p) not in (int,float) or not isfinite(p) or not 0<=p<=1 for p in pvalues):
        raise ValueError("invalid p family")
    m=len(pvalues);out=[0.0]*m; floor=0.0
    for rank,(i,p) in enumerate(sorted(enumerate(pvalues),key=lambda x:x[1])):
        floor=max(floor,min(1,(m-rank)*p));out[i]=floor
    return out

def paired_days(candidate, comparator, expected_days, expected_per_day):
    # Explicit scheduled id accounting, including misses and deliberate cash.
    if type(expected_days) is not int or type(expected_per_day) is not int or expected_days<2 or expected_per_day<1:
        raise ValueError("invalid expected schedule")
    ids={(d,j) for d in range(expected_days) for j in range(expected_per_day)}
    def read(rows):
        out={}
        for d,j,net,state in rows:
            k=(d,j)
            if k in out or k not in ids or type(d) is not int or type(j) is not int or type(net) not in (int,float) or not isfinite(net):
                raise ValueError("duplicate, unexpected or invalid attempt")
            if state not in ("complete","partial","cash","miss","invalid") or state in ("cash","miss") and net!=0:
                raise ValueError("invalid status or missed attempt PnL")
            if state=="invalid":
                raise ValueError("ungradable unresolved data or inventory")
            out[k]=net
        if set(out)!=ids:raise ValueError("missing scheduled attempt")
        return [mean(out[d,j] for j in range(expected_per_day)) for d in range(expected_days)]
    a,b=read(candidate),read(comparator)
    return a,[x-y for x,y in zip(a,b)]

def block_bound(values, margin, *, seed=26122027, draws=10000, block=7):
    if len(values)<block*2 or type(block) is not int or block<1 or type(draws) is not int or draws<100 or not isfinite(margin):
        return None
    if any(type(x) not in (int,float) or not isfinite(x) for x in values) or max(values)==min(values):
        return None
    n=len(values);observed=mean(values);rng=Random(seed)
    estimates=[]
    for _ in range(draws):
        idx=[]
        while len(idx)<n:
            start=rng.randrange(n);idx.extend((start+k)%n for k in range(block))
        estimates.append(mean(values[j] for j in idx[:n]))
    estimates.sort()
    lower=estimates[int(.025*draws)]
    p=(1+sum(x-observed>=observed-margin for x in estimates))/(draws+1)
    return {"estimate":observed,"lower":lower,"p":p}

def family_decision(families, *, expected=2):
    # Intersection-union: one failed or undefined endpoint prevents claim.
    if len(families)!=expected:raise ValueError("family count changed")
    ps=[]
    for endpoints in families:
        if not endpoints or any(x is None for x,margin in endpoints):ps.append(1.0)
        else:ps.append(max(x["p"] for x,margin in endpoints))
    adjusted=holdem(ps)
    return [bool(endpoints and all(x is not None and x["lower"]>margin for x,margin in endpoints) and adj<=.05)
            for endpoints,adj in zip(families,adjusted)],adjusted

class Tests(unittest.TestCase):
    def test_purge_embargo(self):
        good=Span(70,80,90);bad=Span(90,95,100)
        vgood=Span(111,120,130);vbad=Span(109,120,130)
        tgood=Span(211,220,230);tbad=Span(199,220,230)
        self.assertEqual(strict_split([good,bad],[vgood,vbad],[tgood,tbad],100,200,300,10),([good],[vgood],[tgood]))
    def test_holm_stepdown(self):
        self.assertEqual(holdem([.03,.01,.04]),[.06,.03,.06])
        for bad in [[],[float("nan")],[-.01],[1.01]]:
            with self.assertRaises(ValueError):holdem(bad)
    def test_attempt_denominator_and_pair(self):
        a=[(0,0,20,"complete"),(0,1,0,"miss"),(1,0,-4,"partial"),(1,1,0,"cash")]
        b=[(0,0,0,"cash"),(0,1,0,"miss"),(1,0,0,"cash"),(1,1,0,"cash")]
        self.assertEqual(paired_days(a,b,2,2),([10,-2],[10,-2]))
        for bad in [a[:-1],a+[a[0]],[(0,0,20,"miss")]+a[1:],[(0,0,20,"invalid")]+a[1:]]:
            with self.assertRaises(ValueError):paired_days(bad,b,2,2)
    def test_block_null_and_positive_control(self):
        rng=Random(11)
        noise=[rng.gauss(0,2) for _ in range(90)]
        null=block_bound(noise,1,draws=1000)
        positive=block_bound([x+20 for x in noise],1,draws=1000)
        self.assertLess(null["lower"],1);self.assertGreater(positive["lower"],1)
        self.assertGreater(null["p"],.05);self.assertLess(positive["p"],.025)
        self.assertIsNone(block_bound([0]*90,1));self.assertIsNone(block_bound([1]*5,1))
        self.assertEqual(family_decision([[(positive,1)],[(null,1)]])[0],[True,False])
        self.assertEqual(family_decision([[(positive,1),(None,1)],[(positive,1)]])[0],[False,True])
        with self.assertRaises(ValueError):family_decision([[(positive,1)]])
    def test_significant_prediction_not_profit(self):
        predictive={"p":.001,"lower":.05}
        negative={"p":.99,"lower":-20}
        self.assertEqual(family_decision([[(predictive,.01),(negative,0)],[(None,0)]])[0],[False,False])
        # Significant p can still fail the conservative confidence-margin screen.
        weak_bound={"p":.03,"lower":0.0}
        self.assertEqual(family_decision([[(predictive,.01),(weak_bound,0.10)],[(predictive,.01)]])[0],[False,True])

if __name__=="__main__":unittest.main(verbosity=2)
