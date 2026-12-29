from analysis import *
from collections import Counter
records=[json.loads(x) for x in Path("acquisition.jsonl").read_text().splitlines()]
c=Counter()
for row in records:
    d=load(row)
    for k in range(96):
        t=d.start+k*900*U
        a,_=attempt(d,t,60*U);b,_=attempt(d,t+300*U,60*U)
        c[(a,b)]+=1
print(json.dumps({"paired_status_cross_tab":{a+"__"+b:n for (a,b),n in sorted(c.items())},"note":"965 paired known outcomes include cash no-entry; original paired summary closed label means paired known, not both legs closed."},indent=2))
