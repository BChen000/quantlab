import sys; sys.path.insert(0,'code'); import c13_engine as E, numpy as np, json, time; from multiprocessing import Pool
def one(s):
    rng=np.random.default_rng(1000+s); G,N,T,H,_=E.run(E.score(range(1,12),E.fake(rng))); return G.mean()*252,N.mean()*252,E.nw(G),T.mean(),H.mean()
if __name__=='__main__':
    t=time.time(); print('one fake',[round(float(x),4) for x in one(0)],round(time.time()-t,1),'s',flush=True)
    with Pool(2) as p: R=np.array(p.map(one,range(300),chunksize=10))
    sd=R[:,0].std(ddof=1); G,N,T,H,_=E.run(E.score(range(1,12))); se=E.nw(G); z=3.13; from statistics import NormalDist as ND; noise=max(sd,se); f=ND().cdf
    o=dict(fakes=300,fake_mean=float(R[:,0].mean()),fake_noise=float(sd),fake_own_noise_estimate=float(R[:,2].mean()),real_score_noise=se,noise_used=float(noise),stocks_held_fake=float(R[:,4].mean()),stocks_held_real=float(H.mean()),turnover_real_per_month=float(T.mean()),real_cost_year=float((G-N).mean()*252),chance_4pct_strict=float(1-f(z-.04/noise)),chance_4pct_loose=float(1-f(1.645-.04/noise)),chance_3pct_strict=float(1-f(z-.03/noise)),chance_2pct_loose=float(1-f(1.645-.02/noise)),planted_4pct_found_strict=float(((R[:,0]+.04)>z*noise).mean()),false_alarms_loose=float((R[:,0]>1.645*noise).mean()),smallest_edge_80pct_strict=float((z+.8416)*noise)); json.dump(dict(o,fake_gross=R[:,0].tolist(),fake_net=R[:,1].tolist()),open('results/cycle13_gate.json','w'),indent=1)
    for k,v in o.items(): print(k,round(v,4))
