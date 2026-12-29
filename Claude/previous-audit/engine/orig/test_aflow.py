import unittest
import numpy as np
import aflow as a
from dataclasses import replace

class TestAflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i=a.generate(11,650);cls.good=a.validate(cls.i);cls.s=a.partitions(cls.i,cls.good)
        cls.m=a.train(cls.i,cls.s["train"][1]);cls.r=a.assess(cls.i,cls.m,*cls.s["test"])
    def test_split_and_train_guard(self):
        self.assertEqual(self.s["train"][0].sum(),90*288)
        self.assertEqual(self.s["validation"][0].sum(),30*288)
        self.assertEqual(self.s["test"][0].sum(),90*288)
        for name,lo,hi in [("train",0,90*a.DAY),("validation",90*a.DAY,120*a.DAY),("test",120*a.DAY,210*a.DAY)]:
            _,ok=self.s[name];t=self.i.t[ok]
            self.assertTrue(np.all(t-300>=lo+(660 if lo else 0)))
            self.assertTrue(np.all(t+311<hi))
        with self.assertRaises(ValueError):a.train(self.i,self.s["test"][1])
        mixed=self.s["train"][1].copy();mixed[120*288+10]=True
        with self.assertRaises(ValueError):a.train(self.i,mixed)
    def test_future_receipt(self):
        row=90*288+10
        receipt=self.i.receipt.copy();receipt[row]+=1
        self.assertFalse(a.validate(replace(self.i,receipt=receipt))[row])
    def test_duplicate_grid(self):
        t=self.i.t.copy();t[1]=t[0]
        with self.assertRaises(ValueError):a.validate(replace(self.i,t=t))
    def test_train_only_suffix_and_quantiles(self):
        x=self.i.x.copy(); y=self.i.y.copy(); x[90*288:]*=999; y[90*288:]=999
        other=a.train(replace(self.i,x=x,y=y),self.s["train"][1])
        np.testing.assert_array_equal(self.m.B.beta,other.B.beta)
        np.testing.assert_array_equal(self.m.BA.beta,other.BA.beta)
        self.assertEqual(self.m.qR,other.qR)
        t=self.i.x[self.s["train"][1]]
        self.assertAlmostEqual(self.m.qD,np.quantile(t[:,1],.20))
        self.assertAlmostEqual(self.m.qV,np.quantile(t[:,2],.80))
        r=t[:,0]-self.m.contemp.predict(t[:,a.CONT])
        self.assertAlmostEqual(self.m.qR,np.quantile(r,.90))
    def test_ridge_independent_closed_form(self):
        x=np.array([[1,5],[2,5],[3,5],[4,5]]*10,dtype=float); y=2*x[:,0]+7
        m=a.fit_ridge(x,y)
        z=(x[:,0]-x[:,0].mean())/x[:,0].std()
        b=sum(z*(y-y.mean()))/(sum(z*z)+1)
        self.assertAlmostEqual(m.beta[0],b);self.assertEqual(m.beta[1],0)
        self.assertAlmostEqual(m.intercept,y.mean())
    def test_future_label_missing_never_changes_signal(self):
        y=self.i.y.copy(); y[120*288+100:]=np.nan
        other=replace(self.i,y=y); good=a.validate(other)
        r=a.assess(other,self.m,*a.partitions(other,good)["test"])
        np.testing.assert_array_equal(r["signal_a"],self.r["signal_a"])
        np.testing.assert_array_equal(r["pred_a"],self.r["pred_a"])
        self.assertEqual(a.joint_gate(r)["status"],"ungradable")
    def test_cost_math_and_hurdle(self):
        y=0.; s=2.;f=80.;concession=2.
        expected=10000*((1-.0003)/(1+.0003)*(1-.008)-(1+.008))
        self.assertAlmostEqual(a.return_net(y,s,f,concession),expected,places=9)
        self.assertAlmostEqual(a.return_net(a.hurdle(s,f,concession),s,f,concession),0,places=8)
    def test_all_attempt_denominator(self):
        stats=a.aggregate(self.r); b,ba=self.r["costs"]["base"]
        self.assertEqual(stats["scheduled"],25920)
        self.assertAlmostEqual(stats["net_base"],sum(ba)/25920)
        self.assertAlmostEqual(stats["increment_base"],sum(ba-b)/25920)
        self.assertGreater(self.r["signal_a"].sum(),30)
        self.assertEqual(np.count_nonzero(ba),self.r["signal_a"].sum())
        self.assertLess(stats["net_base"],ba[self.r["signal_a"]].mean())
    def test_no_retuning_stress(self):
        for b,ba in self.r["costs"].values():
            self.assertTrue(np.all(ba[~self.r["signal_a"]]==0))
            self.assertTrue(np.all(b[~self.r["signal_b"]]==0))
    def test_null_and_subcost(self):
        for p in (0,25):
            r=a.run(11,p)
            self.assertNotEqual(r["gate"]["status"],"synthetic_positive_control_pass")
            self.assertEqual(r["test"]["trades_BA"],0)
    def test_positive_and_severe_block(self):
        self.assertEqual(a.joint_gate(self.r)["status"],"synthetic_positive_control_pass")
        r={**self.r,"costs":{**self.r["costs"],"severe":(self.r["costs"]["severe"][0],-np.abs(self.r["costs"]["severe"][1]))}}
        self.assertEqual(a.joint_gate(r)["status"],"synthetic_fail")
    def test_missing_features_denominator(self):
        valid=self.i.valid.copy();valid[120*288:121*288]=False
        other=replace(self.i,valid=valid)
        r=a.assess(other,self.m,*a.partitions(other,a.validate(other))["test"])
        self.assertEqual(len(r["good"]),25920)
        self.assertFalse(np.any(r["signal_a"][:288]))
        self.assertEqual(a.joint_gate(r)["status"],"ungradable")

if __name__=="__main__":unittest.main(verbosity=2)

