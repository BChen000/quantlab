import csv,json
from reproduce import rows,iss,rel,usda,sig
W=json.load(open('wholesale_scores.json')); S=json.load(open('specialty_scores.json')); wi=list(csv.DictReader(open('wholesale_inputs.csv'))); si=list(csv.DictReader(open('specialty_inputs.csv')))
# blended price, specialty price, specialty share now, share a year earlier: re-read from the filings today
px={'2018-04-02':(1.545,1.933),'2018-07-23':(1.694,1.941),'2018-10-01':(1.307,1.890),'2019-01-04':(1.311,1.958),'2019-04-01':(1.373,1.954),'2019-07-22':(1.062,1.917),'2020-09-28':(1.078,1.880),'2021-01-05':(1.227,1.854),'2021-03-29':(1.246,1.895),'2021-07-19':(1.324,1.885),'2021-09-28':(1.238,1.851)}
sh={'2019-01-04':(.235,.226),'2019-04-01':(.247,.243),'2019-07-22':(.233,.255),'2019-09-30':(.222,.238),'2020-01-06':(.223,.235),'2020-03-30':(.230,.247),'2021-07-19':(.274,.244),'2021-09-28':(.289,.260),'2021-12-28':(.303,.264),'2022-03-29':(.331,.274),'2022-07-19':(.340,.274)}
mw=ms=0;nw=ns=0;bad=[];ew=[];es=[];e1s=[]
for k,(r,w,s) in enumerate(zip(rows,wi,si)):
    pri=rel[k];V=iss[pri][0]/1000;f=float(iss[pri][1])/100
    d=(float(w['current_cents'])-float(w['prior_cents']))/100*V*(1-f)
    for t,u,b in (('rev','revenue',r['prior']),('gp','gp',r['gp0'])):
        v=b+d-(0 if t=='rev' else r['price']-r['gpc']); mw=max(mw,abs(v-W['rows'][k][u]['forecast']['W1']));nw+=1
        if 'B3' in r[t] and t=='rev': ew.append(abs(v-r['actual']))
    if s['eligibility'].startswith('eligible'):
        lst=rel[k+3]; A,Sp=px[pri]; a,b=sh[lst]
        if (A,Sp,a,b)!=tuple(float(s[c]) for c in('lag_blended','lag_specialty','last_current_special_share','last_prior_special_share')) or s['last_reported_date']!=lst: bad.append((r['obs'],A,Sp,a,b,s))
        s1=f+a-b;C0=(A-f*Sp)/(1-f);C1=C0+float(usda[r['signal']][1])-float(usda[r['signal']][0]);v=r['rev']['E1']+V*(s1-f)*(Sp-C1)
        ms=max(ms,abs(v-S['rows'][k]['revenue']['forecast']['S1']));ns+=1;es.append(abs(v-r['actual']));e1s.append(abs(r['rev']['E1']-r['actual']))
print('W1 forecasts',nw,'max diff',mw,'MAE14',sum(ew)/len(ew)); print('S1 forecasts',ns,'max diff',ms,'input mismatches',bad,'MAE',sum(es)/len(es),'E1 same rows',sum(e1s)/len(e1s))
