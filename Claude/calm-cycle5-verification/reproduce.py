import json, math
from fractions import Fraction as F
# typed from the original documents read today: USDA text files and Cal-Maine 8-K exhibits
usda={ # signal date: (year-ago price, current price, year-ago ratio, current ratio)
'2019-02-28':('0.962','0.800','11.6','9.6'),'2019-05-31':('1.01','0.373','11.3','4.6'),'2019-08-30':('0.889','0.224','10.5','2.5'),
'2019-11-27':('0.690','0.406','8.5','4.7'),'2020-02-28':('0.797','0.453','9.5','5.2'),'2020-05-29':('0.373','0.797','4.6','10.1'),
'2020-08-28':('0.224','0.475','2.5','6.1'),'2020-11-30':('0.407','0.750','4.7','8.5'),'2021-02-26':('0.487','0.670','5.6','6.6'),
'2021-05-28':('0.797','0.568','10.1','4.4'),'2021-08-31':('0.475','0.578','6.1','4.1'),'2021-11-30':('0.750','0.623','8.5','5.3'),
'2022-02-28':('0.670','1.27','6.6','9.9'),'2022-05-31':('0.569','2.21','4.4','13.8'),'2022-08-31':('0.580','2.61','4.1','16.1'),
'2022-11-30':('0.626','2.82','5.4','19.7')}
# issuer release date: (dozens sold k, specialty %, dozens produced k, net sales k, gross profit k)
iss={'2018-04-02':(273209,'24.3',221119,435820,120098),'2018-07-23':(251955,'25.5',215729,443095,141216),'2018-10-01':(250060,'23.8',209212,340583,57128),
'2019-01-04':(262263,'23.5',222955,356040,70535),'2019-04-01':(271805,'24.7',222213,383992,82441),'2019-07-22':(254772,'23.3',222325,280573,12755),
'2019-09-30':(254424,'22.2',214298,241166,-21125),'2020-01-06':(261026,'22.3',231467,311522,29375),'2020-03-30':(271278,'23.0',239072,345588,49828),
'2020-07-20':(282422,'24.4',242962,453333,121510),'2020-09-28':(263994,'26.0',231161,292782,16765),'2021-01-05':(273651,'26.4',251914,347328,58451),
'2021-03-29':(279715,'27.4',248130,359080,47517),'2021-07-19':(255851,'27.4',239632,349798,37929),'2021-09-28':(259385,'28.9',236458,331704,6645),
'2021-12-28':(276108,'30.3',256786,390903,43747),'2022-03-29':(287651,'33.1',264433,477485,91582),'2022-07-19':(271968,'34.0',264650,592964,195085),
'2022-09-27':(275317,'34.7',257654,658344,217490),'2022-12-28':(284086,'33.8',261358,801700,317849)}
rel=sorted(iss); sig=sorted(usda); rows=[]
for k,s in enumerate(sig):
    pri,act=rel[k],rel[k+4]; assert pri<s<act
    p0,p1,r0,r1=map(F,usda[s]); V,sp,P,R0,G0=iss[pri]; sp=F(sp)/100
    price=(p1-p0)*F(V,1000)*(1-sp); feed=F('3.5')*(p1/r1-p0/r0)*F(P,1000)
    rows.append(dict(obs=s[:7],signal=s,release=act,prior=float(F(R0,1000)),actual=float(F(iss[act][3],1000)),gp0=float(F(G0,1000)),gpa=float(F(iss[act][4],1000)),
      price=float(price),gpc=float(price-feed)))
for i,r in enumerate(rows):
    h=[q for q in rows[:i] if q['release']<r['signal']]
    for t,b,a,c in (('rev','prior','actual','price'),('gp','gp0','gpa','gpc')):
        f={'B0':r[b],'E1':r[b]+r[c]}
        if h: f['B1']=h[-1][a]; f['B2']=r[b]+h[-1][a]-h[-1][b]
        if len(h)>=2:
            q=h[-4:]; f['B3']=r[b]+sum(x[a]-x[b] for x in q)/len(q); f['E2']=f['B3']+r[c]-sum(x[c] for x in q)/len(q)
        r[t]=f
if __name__=='__main__':
    H=json.load(open('harder_benchmarks.json')); mx=0; n=0
    for r,o in zip(rows,H['rows']):
        assert o['release']==r['signal'] and o['issuer']==r['release']
        for t,u in (('rev','revenue'),('gp','gp')):
            assert set(o[u]['forecast'])==set(r[t]),(r['obs'],t)
            assert abs(o[u]['actual']-r['actual' if t=='rev' else 'gpa'])<1e-9
            for m,v in r[t].items(): mx=max(mx,abs(v-o[u]['forecast'][m])); n+=1
    print('forecasts compared',n,'largest difference $m',mx)
    import csv
    bad=[]
    for r,c in zip(sig,csv.DictReader(open('calm_inputs.csv'))):
        k=sig.index(r); pri,act=iss[rel[k]],iss[rel[k+4]]; u=usda[r]
        exp=dict(egg_prior=u[0],egg_current=u[1],ratio_prior=u[2],ratio_current=u[3],sold_m=pri[0]/1000,specialty_frac=float(pri[1])/100,produced_m=pri[2]/1000,revenue_prior_m=pri[3]/1000,revenue_actual_m=act[3]/1000,gp_prior_m=pri[4]/1000,gp_actual_m=act[4]/1000)
        for a,b in exp.items():
            if abs(float(c[a])-float(b))>1e-9: bad.append((r,a,c[a],b))
        if c['usda_release']!=r or c['issuer_release']!=rel[k+4]: bad.append((r,'date'))
    print('input values checked',16*13,'mismatches',bad)
    for t,a in (('rev','actual'),('gp','gpa')):
        el=[r for r in rows if 'B3' in r[t]]
        print(t,'n',len(el),{m:round(sum(abs(r[t][m]-r[a]) for r in el)/len(el),3) for m in ('B0','B1','B2','B3','E1','E2')})
        print('   E1 all16',round(sum(abs(r[t]['E1']-r[a]) for r in rows)/16,3),'B0 all16',round(sum(abs(r[t]['B0']-r[a]) for r in rows)/16,3),'E1 beats B0',sum(abs(r[t]['E1']-r[a])<abs(r[t]['B0']-r[a]) for r in rows),'E1 beats B1 (15)',sum(abs(r[t]['E1']-r[a])<abs(r[t]['B1']-r[a]) for r in rows if 'B1' in r[t]))
    print('yoy direction hits',sum((r['rev']['E1']-r['prior'])*(r['actual']-r['prior'])>0 for r in rows))
