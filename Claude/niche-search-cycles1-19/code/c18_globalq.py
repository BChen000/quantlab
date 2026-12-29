import zipfile, csv, io, os, json, numpy as np; from statistics import NormalDist as ND
P='/home/claude/sec/gq/me_prof_monthly_2025.zip'; T='data/globalq_size_grossprofit_to2022.csv'
if os.path.exists(P):
    z=zipfile.ZipFile(P); W=[]
    for k in ('gpa','glaq_1'):
        for r in csv.reader(io.StringIO(z.read(f'me_prof_monthly_2025/portf_me_{k}_monthly_2025.csv').decode('latin1'))):
            if r and r[0].isdigit() and int(r[0])<=2022: W.append([k]+r)
    csv.writer(open(T,'w',newline='')).writerows([['measure','year','month','size','rank','stocks','ret_vw']]+W); z.close(); os.remove(P)
R=[r for r in csv.reader(open(T))][1:]
def nw(y,L=6):
    e=y-y.mean(); v=(e@e)/len(y)
    for l in range(1,L+1): v+=2*(1-l/(L+1))*(e[l:]@e[:-l])/len(y)
    return float(np.sqrt(v/len(y)))
out={}
for k in ('gpa','glaq_1'):
    M=sorted({int(r[1])*100+int(r[2]) for r in R if r[0]==k}); ix={x:i for i,x in enumerate(M)}; X=np.full((len(M),3,5),np.nan)
    for r in R:
        if r[0]==k: X[ix[int(r[1])*100+int(r[2])],int(r[3])-1,int(r[4])-1]=float(r[6])/100
    M=np.array(M); f=lambda y:dict(months=len(y),year=round(float(y.mean()*12),4),z=round(float(y.mean()/nw(y)),2),p=round(1-ND().cdf(y.mean()/nw(y)),5)); out[k]={}
    for nm,m in ((f'main {M[0]} to 201206',M<=201206),('to 1989',M<199000),('1990s',(M>=199000)&(M<200000)),('2000-201206',(M>=200000)&(M<=201206)),('our years 201207-202212',M>=201207)):
        if m.sum()<24: continue
        s=X[m,0]; g=X[m,2]; out[k][nm]=dict(small_top_minus_bottom=f(s[:,4]-s[:,0]),small_top_minus_average=f(s[:,4]-s.mean(1)),small_bottom_minus_average=f(s[:,0]-s.mean(1)),big_top_minus_bottom=f(g[:,4]-g[:,0])); print(k,nm); [print('    ',a,b) for a,b in out[k][nm].items()]
json.dump(out,open('results/cycle18_globalq.json','w'),indent=1)
