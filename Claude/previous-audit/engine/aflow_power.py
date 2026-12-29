import sys;sys.path.insert(0,"orig")
import numpy as np,aflow as a
from dataclasses import replace
print("planted 5-min effect -> gate status (seeds 11,29,47)")
for p in (0,25,50,100,150,170,180,200,250,300,650):
    print("  +%d bp"%p,[ (lambda r:(r["gate"]["status"],r["test"]["trades_BA"],round(r["test"]["mse_reduction"],3)))(a.run(s,p)) for s in (11,29,47)])
i=a.generate(11,0);print("feature window coded (s):",int((i.end-i.start)[0]),"| protocol says 60")
g=a.validate(i);s=a.partitions(i,g);m=a.train(i,s["train"][1]);x=i.x.copy();x[120*288+50,4]=73707.  # one real-sized OFI outlier
j=replace(i,x=x);r0=a.assess(i,m,*s["test"]);r1=a.assess(j,m,*s["test"]);print("one OFI value of 73,707 in the test set: baseline MSE",round(r0["errb"].mean(),1),"->",round(r1["errb"].mean(),1))
