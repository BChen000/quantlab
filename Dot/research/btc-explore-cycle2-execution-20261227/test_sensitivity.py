import unittest
import numpy as np
from sensitivity import path,quote,U
def q(times, depth=1000, e=None):
 l=np.array(times,dtype='int64')
 return 0,l,l.copy() if e is None else np.array(e),np.array([[99.,101.,depth,depth]]*len(l))
class Tests(unittest.TestCase):
 def test_fee_accounting(self):
  b=q([0,60*U]);c,n,g,lb,h=path(b,1,60*U,10,'original','binance-us')
  self.assertEqual(c['completed'],1);self.assertAlmostEqual(n,(99*.9998*.999/(101*1.0002*1.001)-1)*10000);self.assertAlmostEqual(g,0);self.assertEqual(h,0)
 def test_partial_and_no_reuse(self):
  b=q([0,60*U],.1);c,n,g,lb,h=path(b,1,60*U,10,'retry','binance-us')
  self.assertEqual(c['buy_fills'],1);self.assertEqual(c['sell_fills'],1);self.assertEqual(h,0);self.assertGreater(n,-1)
 def test_retry_fresh(self):
  b=q([0,U,2*U,60*U,61*U,62*U],.1);c,n,g,lb,h=path(b,1,60*U,10,'retry','binance-us')
  self.assertEqual(c['buy_fills'],3);self.assertEqual(c['sell_fills'],3);self.assertEqual(h,0)
 def test_missing_exit(self):
  c,n,g,lb,h=path(q([0]),1,60*U,10,'retry','binance-us')
  self.assertIsNone(n);self.assertIsNone(g);self.assertEqual(lb,-10000);self.assertGreater(h,0)
 def test_stale_tie_future(self):
  self.assertEqual(quote(q([0]),2*U)[1],'stale')
  self.assertEqual(quote(q([0,0]),1)[1],'ambiguous')
  self.assertEqual(quote(q([0],e=[1]),2)[1],'clock')
  self.assertEqual(quote(q([100]),100)[1],'missing')
 def test_cap(self):
  c,n,g,lb,h=path(q([0,60*U],.1),1,60*U,10,'original','kraken')
  self.assertEqual(c['entry_misses'],1);self.assertEqual(n,0);self.assertEqual(h,0)
if __name__=='__main__':unittest.main()
