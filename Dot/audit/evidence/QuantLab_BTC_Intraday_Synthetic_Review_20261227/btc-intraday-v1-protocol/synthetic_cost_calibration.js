// SYNTHETIC ONLY: no I/O except stdout; no market data or real strategy simulation.
// Fixed 90-day, 96-attempt/day paired thought experiment. Gross effects are planted.
const bp=1e-4;
let seed=26122027>>>0;
function rng(){seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return (seed>>>0)/4294967296}
function gaussian(){return Math.sqrt(-2*Math.log(Math.max(rng(),1e-12)))*Math.cos(2*Math.PI*rng())}
const D=90,N=96;const draws=[];let day=0;
for(let d=0;d<D;d++){day=.55*day+gaussian()*4;let a=[];for(let j=0;j<N;j++)a.push({candidate:day+gaussian()*20,shift:day+gaussian()*20});draws.push(a)}
const boot=[];for(let k=0;k<10000;k++){let idx=[];while(idx.length<D){let st=Math.floor(rng()*D);for(let i=0;i<7&&idx.length<D;i++)idx.push((st+i)%D)}boot.push(idx)}
function mean(arr){return arr.reduce((s,v)=>s+v,0)/arr.length}
function lower(arr){let x=boot.map(ix=>mean(ix.map(i=>arr[i]))).sort((a,b)=>a-b);return x[Math.floor(.025*x.length)]}
function pnl(gross,fee,slip){return ((1+gross*bp)*(1-slip*bp)*(1-fee*bp)/((1+slip*bp)*(1+fee*bp))-1)/bp}
const result=[];
for(const mu of [0,.58,25,200])for(const fee of [10,38,80]){const c=draws.map(row=>mean(row.map(x=>pnl(mu+x.candidate,fee,2))));const b=draws.map(row=>mean(row.map(x=>pnl(x.shift,fee,2))));const dif=c.map((x,i)=>x-b[i]);let net=mean(c),lb=lower(c),delta=mean(dif),dlb=lower(dif);result.push({synthetic_planted_gross_bp:mu,fee_each_leg_bp:fee,synthetic_net_bp_per_attempt:+net.toFixed(3),lower_97_5pct_block_bound:+lb.toFixed(3),paired_increment_bp:+delta.toFixed(3),paired_lower_97_5pct:+dlb.toFixed(3),clears_example_gate:lb>1&&dlb>.25})}
if(result.filter(r=>r.synthetic_planted_gross_bp<200).some(r=>r.clears_example_gate)||result.filter(r=>r.synthetic_planted_gross_bp===200).some(r=>!r.clears_example_gate))throw Error("Synthetic gate calibration regression");
console.log(JSON.stringify({scope:"SYNTHETIC ONLY — not designed as real market model",seed:26122027,n_days:D,attempts_day:N,block_days:7,bootstrap_draws:10000,result},null,2));