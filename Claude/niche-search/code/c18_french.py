import zipfile, numpy as np, json, csv, os
P='/home/claude/sec/ff/25_Portfolios_ME_OP_5x5_CSV.zip'; T='data/french_size_profitability_ew_to2022.csv'
if os.path.exists(P):
    t=zipfile.ZipFile(P); t=t.read(t.namelist()[0]).decode('latin1').split('\n'); i=next(k for k,l in enumerate(t) if 'Average Equal Weighted Returns -- Monthly' in l); H=[x.strip() for x in t[i+1].split(',')]; R=[]
    for l in t[i+2:]:
        w=[x.strip() for x in l.split(',')]
        if not(w[0].isdigit() and len(w[0])==6): break
        if w[0]<='202212': R.append(w)
    del t; csv.writer(open(T,'w',newline='')).writerows([['month']+H[1:]]+R); os.remove(P); o='/home/claude/sec/ff/Portfolios_Formed_on_OP_CSV.zip'; os.path.exists(o) and os.remove(o)
R=list(csv.reader(open(T))); M=np.array([int(r[0]) for r in R[1:]]); X=np.array([[float(v) for v in r[1:26]] for r in R[1:]]); X[X<-99]=np.nan; X/=100; assert M.max()<=202212
def nw(y,L=6):
    e=y-y.mean(); v=(e@e)/len(y)
    for l in range(1,L+1): v+=2*(1-l/(L+1))*(e[l:]@e[:-l])/len(y)
    return float(np.sqrt(v/len(y)))
from statistics import NormalDist as ND
S=(X[:,0:5]+X[:,5:10])/2; gap=S[:,4]-S[:,0]; top=S[:,4]-S.mean(1); bot=S[:,0]-S.mean(1); big=X[:,24]-X[:,20]; out={}
def q(y,m): y=y[m]; return dict(months=int(m.sum()),year=round(float(y.mean()*12),4),z=round(float(y.mean()/nw(y)),2),p=round(1-ND().cdf(y.mean()/nw(y)),5))
W={'main 1963-07 to 2012-06':(M>=196307)&(M<=201206),'1963-1979':(M<198001),'1980-1999':(M>=198001)&(M<200001),'2000-2012-06':(M>=200001)&(M<=201206),'our years 2012-07 to 2022':(M>=201207)}
for k,m in W.items(): out[k]=dict(top_minus_bottom=q(gap,m),top_minus_average=q(top,m),bottom_minus_average=q(bot,m),largest_stocks_gap=q(big,m)); print(k); [print('   ',a,b) for a,b in out[k].items()]
y=M//100; m=W['main 1963-07 to 2012-06']; out['years_top_beat_average']=[int(sum(top[m&(y==u)].sum()>0 for u in range(1964,2012))),48]; print('calendar years top beat average, 1964-2011:',out['years_top_beat_average']); json.dump(out,open('results/cycle18_french.json','w'),indent=1)
