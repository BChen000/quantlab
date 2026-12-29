import sys
f,exp=sys.argv[1],sys.argv[2]; g={}
for l in open(f).read().replace('\n',';').split(';'):
    p=l.replace(',',' ').split()
    if len(p)<2: continue
    c=g.setdefault(p[0][0],[0,0]); c[0]+=len(p)-1; c[1]+=sum(map(int,p[1:]))
bad=[]
for x in exp.split():
    k,n,s=x.split(':')
    if g.get(k)!=[int(n),int(s)]: bad.append((k,g.get(k),[int(n),int(s)]))
print('letters',len(g),'events',sum(v[0] for v in g.values()),'mismatched',bad)
