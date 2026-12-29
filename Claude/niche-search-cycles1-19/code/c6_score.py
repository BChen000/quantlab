import sys; sys.path.insert(0,'/home/claude/work/ind/code')
from c6_run import *
E=pickle.load(open(S+'events6.pkl','rb')); N={1:'Insider cluster buys',2:'Double earnings surprise',3:'Backlog growth',4:'Spin-offs',5:'Early filers',6:'Unchanged reports',7:'Shrinking share count',8:'New large stakes 13D'}; out={}; al=[]
for k in range(1,9):
    c,rows,XS=evaluate(E[k],180 if k==1 else 90,spin=(k==4)); f=lambda a,b:(lambda d:dt.date(a,1,1)<=d<=dt.date(b,12,31))
    o=dict(name=N[k],count=c,all=stats(rows,XS,f(2011,2022)),clean_2019_2022=stats(rows,XS,f(2019,2022)),y2011_2018=stats(rows,XS,f(2011,2018)),by_year={y:round(float(np.mean([r[3] for r in rows if r[1].year==y])),3) for y in range(2011,2023) if sum(r[1].year==y for r in rows)>=10}); out[k]=o
    al+=[(k,)+r for r in rows]; pickle.dump((rows,XS),open(S+f'score6_{k}.pkl','wb'))
    print(k,N[k],c); [print('   ',z,{a:(float(b) if isinstance(b,np.floating) else b) for a,b in o[z].items()}) for z in ('all','clean_2019_2022','y2011_2018')]; print('    by year',o['by_year'],flush=True)
json.dump(out,open(R+'results/cycle6.json','w'),indent=1,default=float)
with open(R+'results/cycle6_rows.csv','w') as w:
    q=csv.writer(w); q.writerow('idea,ticker,entry,return63,gap63,gap21,gap63_5days_late,dollar_volume,momentum126'.split(',')); q.writerows([(a,b,c,*(round(float(x),4) for x in r)) for a,b,c,*r in al])
