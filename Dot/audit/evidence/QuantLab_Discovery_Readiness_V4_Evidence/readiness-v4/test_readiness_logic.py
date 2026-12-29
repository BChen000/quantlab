import unittest
from readiness_logic import decide,REQUIRED
class ReadinessTests(unittest.TestCase):
    def setUp(self): self.ok=dict.fromkeys(REQUIRED,True); self.legacy={'engineering_evidence_valid':True,'study_lock_valid':False,'scouting_prerequisites_met':False};self.calendar={'calendar_successor_verified':True}
    def test_pass_even_spy_blocked(self):
        o=decide(self.ok,self.legacy,self.calendar);self.assertTrue(o['independent_discovery_ready']);self.assertFalse(o['legacy_combined_scouting_prerequisites_met']);self.assertFalse(o['legacy_spy_study_lock_valid'])
    def test_calendar_independent(self):
        o=decide(self.ok,self.legacy,{});self.assertTrue(o['independent_discovery_ready']);self.assertFalse(o['spy_calendar_successor_approved_and_verified'])
    def test_each_required_proof_fails_closed(self):
        for key in REQUIRED:
            with self.subTest(key=key):
                for bad in (False,None,1,'true',[]):
                    c=self.ok.copy();c[key]=bad;o=decide(c,self.legacy,self.calendar);self.assertFalse(o['independent_discovery_ready']);self.assertIn(key,o['independent_discovery_blockers'])
                c=self.ok.copy();del c[key];self.assertFalse(decide(c,self.legacy,self.calendar)['independent_discovery_ready'])
    def test_never_authorizes(self):
        for checks in (self.ok,{}):
            o=decide(checks,dict.fromkeys(self.legacy,True),self.calendar)
            for k,v in o.items():
                if k.endswith('_authorized') or k=='scouting_started':self.assertIs(v,False)
    def test_false_legacy_never_manipulated(self):
        o=decide(self.ok, {'engineering_evidence_valid':False,'study_lock_valid':False},{});self.assertFalse(o['legacy_engineering_evidence_valid']);self.assertFalse(o['independent_discovery_ready'])
if __name__=='__main__':unittest.main(verbosity=2)
