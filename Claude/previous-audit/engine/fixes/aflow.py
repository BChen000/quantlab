"""BTC-INTRA-SYN-01 A-FLOW draft: generated feature inputs only; no market adapter."""
from dataclasses import dataclass
import numpy as np
GRID=300
DAY=86400
N_PER=288
EMBARGO=660
TRIM=.01    # features limited to the training 1st/99th percentile
SEED=26122027
SCENARIOS={"favorable":(10.,0.),"base":(80.,2.),"severe":(120.,5.)}
FIELDS=("r","D","logV","I","OFI","spread","RV","sin","cos")

@dataclass
class Inputs:
    t: np.ndarray
    start: np.ndarray
    end: np.ndarray
    receipt: np.ndarray
    label_start: np.ndarray
    label_end: np.ndarray
    label_receipt: np.ndarray
    x: np.ndarray
    y: np.ndarray
    valid: np.ndarray

def generate(seed=11, plant=0.):
    rng=np.random.default_rng(seed)
    t=np.arange(210*N_PER,dtype=np.int64)*GRID
    n=len(t)
    d=rng.uniform(-1,1,n); lv=rng.normal(2,1,n); v=np.exp(lv)
    i=rng.uniform(-1,1,n); ofi=rng.normal(0,1,n)
    spread=rng.uniform(1,3,n); rv=rng.uniform(1,4,n)
    sinus=np.sin(2*np.pi*(t%DAY)/DAY); cos=np.cos(2*np.pi*(t%DAY)/DAY)
    z=rng.normal(size=n)
    r=7*d+2*i+3*z
    latent=(d<-.6)&(lv>2.841621)&(z>1.281552)
    y=rng.normal(0,12,n)+2*d+plant*latent
    x=np.column_stack((r,d,np.log1p(v),i,ofi,spread,rv,sinus,cos))
    return Inputs(t,t-300,t,t.copy(),t.copy(),t+300,t+301,x,y,np.ones(n,dtype=bool))

def validate(inp):
    n=len(inp.t)
    if inp.x.shape!=(n,9) or inp.y.shape!=(n,) or inp.valid.shape!=(n,):
        raise ValueError("shape")
    if not np.array_equal(inp.t,np.arange(210*N_PER,dtype=np.int64)*GRID):
        raise ValueError("missing/duplicate/wrong grid")
    for a in (inp.start,inp.end,inp.receipt,inp.label_start,inp.label_end,inp.label_receipt):
        if a.shape!=(n,) or not np.issubdtype(a.dtype,np.integer):
            raise ValueError("time type/shape")
    good=(inp.start==inp.t-300)&(inp.end<=inp.t)&(inp.end>=inp.start)&(inp.receipt>=inp.end)&(inp.receipt<=inp.t)
    good&=np.isfinite(inp.x).all(axis=1)
    good&=(np.abs(inp.x[:,1])<=1)&(inp.x[:,2]>=0)&(np.abs(inp.x[:,3])<=1)&(inp.x[:,5]>=0)&(inp.x[:,6]>=0)
    return good&inp.valid

def label_valid(inp):
    return ((inp.label_start==inp.t)&(inp.label_end==inp.t+300)&
            (inp.label_receipt>=inp.label_end)&np.isfinite(inp.y))

def partitions(inp, good):
    # All scheduled rows retained; only boundary-safe rows qualify for modelling.
    masks={}
    bounds={"train":(0,90*DAY),"validation":(90*DAY,120*DAY),"test":(120*DAY,210*DAY)}
    for name,(lo,hi) in bounds.items():
        scheduled=(inp.t>=lo)&(inp.t<hi)
        eligible=scheduled&good&(inp.t-300>=lo+(EMBARGO if lo else 0))&(inp.t+300+11<hi)
        masks[name]=(scheduled,eligible)
    return masks

@dataclass(frozen=True)
class Ridge:
    mean: np.ndarray
    scale: np.ndarray
    beta: np.ndarray
    intercept: float
    def predict(self,x):
        return ((x-self.mean)/self.scale)@self.beta+self.intercept

def fit_ridge(x,y):
    if len(x)<30 or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("insufficient fit")
    mean=x.mean(0); scale=x.std(0); scale=np.where(scale>1e-12,scale,1.)
    z=(x-mean)/scale; intercept=float(y.mean())
    beta=np.linalg.solve(z.T@z+np.eye(z.shape[1]),z.T@(y-intercept))
    return Ridge(mean,scale,beta,intercept)

CONT=[1,2,3,5,6,7,8]
@dataclass(frozen=True)
class Model:
    contemp: Ridge
    qD: float
    qV: float
    qR: float
    B: Ridge
    BA: Ridge
    lo: np.ndarray
    hi: np.ndarray
    def flag(self,x):
        residual=x[:,0]-self.contemp.predict(x[:,CONT])
        return ((x[:,1]<=self.qD)&(x[:,2]>=self.qV)&(residual>=self.qR)).astype(float)
    def prediction(self,x):
        x=np.clip(x,self.lo,self.hi)
        a=self.flag(x)
        return self.B.predict(x),self.BA.predict(np.column_stack((x,a))),a

def train(inp, mask):
    if np.any(mask & (inp.t>=90*DAY)):raise ValueError("not training-only")
    mask=mask&label_valid(inp)&(inp.label_receipt<90*DAY)
    x=inp.x[mask]; y=inp.y[mask]
    lo,hi=np.quantile(x,[TRIM,1-TRIM],axis=0); x=np.clip(x,lo,hi)
    c=fit_ridge(x[:,CONT],x[:,0]); res=x[:,0]-c.predict(x[:,CONT])
    qd=float(np.quantile(x[:,1],.2,method="linear"))
    qv=float(np.quantile(x[:,2],.8,method="linear"))
    qr=float(np.quantile(res,.9,method="linear"))
    a=((x[:,1]<=qd)&(x[:,2]>=qv)&(res>=qr)).astype(float)
    return Model(c,qd,qv,qr,fit_ridge(x,y),fit_ridge(np.column_stack((x,a)),y),lo,hi)

def hurdle(spread, fee=80., concession=2.):
    c=(spread/2+concession)/10000
    f=fee/10000
    return 1e4*np.log((1+c)*(1+f)/((1-c)*(1-f)))

def return_net(y, spread, fee, concession):
    # Abstract all-fill monetary hurdle; not an order-book execution simulation.
    c=(spread/2+concession)/10000; f=fee/10000
    return 1e4*(np.exp(y/10000)*(1-c)/(1+c)*(1-f)-(1+f))

def assess(inp, model, scheduled, eligible):
    idx=np.flatnonzero(scheduled); x=inp.x[idx]; y=inp.y[idx]; good=eligible[idx]
    pred_b=np.zeros(len(idx)); pred_a=pred_b.copy(); a=pred_b.copy()
    pred_b[good],pred_a[good],a[good]=model.prediction(x[good])
    threshold=np.full(len(idx),np.inf); threshold[good]=hurdle(x[good,5])
    sb=good&(pred_b>threshold); sa=good&(pred_a>threshold)
    # Same frozen signals in every fee stress; no fill selection/retuning.
    labelgood=label_valid(inp)[idx]
    score=good&labelgood
    costs={}
    for scenario,(fee,concession) in SCENARIOS.items():
        pay=np.zeros(len(idx)); pay[score]=return_net(y[score],x[score,5],fee,concession)
        costs[scenario]=(np.where(sb,pay,0),np.where(sa,pay,0))
    errb=np.zeros(len(idx)); erra=errb.copy()
    errb[score]=(pred_b[score]-y[score])**2; erra[score]=(pred_a[score]-y[score])**2
    reason=np.where(~good,"unavailable_or_purge",np.where(sa,"long","abstain"))
    return dict(idx=idx,good=good,pred_b=pred_b,pred_a=pred_a,a=a,signal_b=sb,signal_a=sa,
                costs=costs,errb=errb,erra=erra,score=score,reason=reason)

def aggregate(res):
    # Every grid including unfilled/unavailable/abstained remains in denominator.
    b,a=res["costs"]["base"]; sev=res["costs"]["severe"][1]
    n=len(b); valid=res["good"].sum()
    return {"scheduled":n,"eligible":int(valid),"coverage":float(valid/n),"label_eligible":int(res["score"].sum()),"missing_eligible_labels":int((res["good"]&~res["score"]).sum()),"flags":int(res["a"].sum()),
            "trades_B":int(res["signal_b"].sum()),"trades_BA":int(res["signal_a"].sum()),
            "mse_reduction":float(1-res["erra"].sum()/res["errb"].sum()) if res["errb"].sum()>0 else None,
            "net_base":float(a.mean()),"increment_base":float((a-b).mean()),"severe_net":float(sev.mean()),
            "costs":{k:{"B":float(x.mean()),"BA":float(y.mean())} for k,(x,y) in res["costs"].items()}}

def joint_gate(res, draws=10000):
    stats=aggregate(res); n=stats["scheduled"]
    if n!=90*N_PER or stats["missing_eligible_labels"] or stats["coverage"]<.99 or stats["mse_reduction"] is None:
        return {"status":"ungradable","reason":"data coverage/undefined"}
    if stats["trades_BA"]<30:   # good data, rule never clears its own costs: that IS an answer
        return {"status":"rejected_no_trades","reason":"fewer than 30 trades on complete data","trades":stats["trades_BA"]}
    b,a=res["costs"]["base"]
    day=lambda x:np.asarray(x).reshape(90,N_PER).sum(1)
    bins=np.column_stack((day(res["errb"]),day(res["erra"]),day(a),day(a-b)))
    rng=np.random.default_rng(SEED)
    indexes=(rng.integers(90,size=(draws,13,1))+np.arange(7))%90
    indexes=indexes.reshape(draws,-1)[:,:90]
    sample=bins[indexes].sum(1)
    if np.any(sample[:,0]<=0):return {"status":"ungradable","reason":"zero bootstrap denominator"}
    dist=np.column_stack((1-sample[:,1]/sample[:,0],sample[:,2]/n,sample[:,3]/n))
    theta=np.array([stats["mse_reduction"],stats["net_base"],stats["increment_base"]])
    margin=np.array([.01,.10,.05])
    if np.any(dist.std(0)<1e-12):return {"status":"ungradable","reason":"degenerate endpoint"}
    lower=np.quantile(dist,.025,axis=0)
    p=(1+np.sum((dist-theta)>=(theta-margin),axis=0))/(draws+1)
    family=float(p.max())
    # No actual QH p from this standalone fixture: conservative two-family Bonferroni
    # bound, not an asserted combined Holm result.
    adjusted=min(1.,2*family)
    success=bool(np.all(lower>margin) and adjusted<=.05 and stats["severe_net"]>0)
    return {"status":"synthetic_positive_control_pass" if success else "synthetic_fail",
            "lower":lower.tolist(),"endpoint_p":p.tolist(),"family_p":family,
            "two_family_conservative_bound":adjusted,"combined_holm":"not integrated"}

def run(seed,plant):
    inp=generate(seed,plant); good=validate(inp); split=partitions(inp,good)
    model=train(inp,split["train"][1])
    validation=assess(inp,model,*split["validation"]); test=assess(inp,model,*split["test"])
    return {"seed":seed,"planted_gross_bp":plant,"train_count":int(split["train"][1].sum()),
            "validation":aggregate(validation),"test":aggregate(test),"gate":joint_gate(test)}
if __name__=="__main__":
    import json
    print(json.dumps([run(11,p) for p in (0,25,650)],indent=2,allow_nan=False))

