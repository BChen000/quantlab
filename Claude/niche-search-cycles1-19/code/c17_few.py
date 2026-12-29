import sys; sys.path.insert(0,'code'); import c16_score as S, numpy as np, json; E=S.E; YY=S.YY; q=S.score(4); rng=np.random.default_rng(4); out={}
for k in (30,50,100):
    v=[]
    for t in range(80):
        j=rng.random(E.m); Z=[]
        for s in q: z=np.where(s[1]>=.8,j[s[0]]+1,0); Z.append((s[0],np.where(np.argsort(np.argsort(-z))<k,1.,0.)))
        N=E.run(Z,top=.99,keep=.99)[1]; v.append([N[YY==y].mean()*252 for y in np.unique(YY)[1:]])
    v=np.array(v); r3=np.array([v[:,a:a+3].mean(1) for a in range(8)]); out[k]=dict(net_year=float(v.mean()),luck_one_year=float(v.std()),share_of_years_behind=float((v<0).mean()),share_of_3_years_behind=float((r3<0).mean()))
json.dump(out,open('results/cycle17_few_stocks.json','w'),indent=1); [print(k,{a:round(b,3) for a,b in o.items()}) for k,o in out.items()]
