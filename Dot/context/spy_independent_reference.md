# QuantLab 1.5 · Independent reference checks

**Independent JavaScript checks · 26 December 2026**

All 34 synthetic assertions passed in V8, including two added checks for invalid or incomplete studies with missing estimates. These functions use supplied arrays and strings only. They do not open files, call QuantLab, connect to a broker or read market prices. No production fix is certified by this result.

# Recorded inputs

Run `selfTest()` for the synthetic checks. For the release inventory, pass the parsed `QuantLab_38.json`, the December 22–23 trial Markdown from Quant Research and `QuantLab_1.5_test_results.txt` as text to `quantChecks().intake(batch, md, log)`. Keep the historical section intact when using a later Page. This is a snapshot check for 1.5. A change to the counts requires reconciliation.

All 38 unique source IDs, their locators and 15 distinct URLs matched the research page. The intake notes name built-in H-0001. The supplied log has 421 passing rows and 52 replay entries. It records 17 distinct planted faults caught after retests. This is a check of the log, independent of the archived engine.

# Adapter instructions

Join regression inputs by unique observation date before passing arrays. The guard distinguishes a perfect fit from a meaningful residual. Use the engine’s specified variance estimator for eligible rows and retain a separate standard-error guard. Never replace a missing statistic with zero.

Use one chronological series per account, market and simulated path. For the long-only minute check, pass contiguous integer minute indices, start marks, start NAV, common lot size, integer participation budget in lots, signed fills in time order, attempted entry count and a carried-price flag. Use a zero inventory start and include empty minutes. Check boundary exposure separately from within-minute profit. A trade begins at flat and ends when inventory returns to zero. Recompute each shifted path from its own fills.

`matched` is a gross exposure diagnostic for aligned intervals. Charge trading costs separately. Run `month` on price history and `matchWeight` on paired gross excess-return history, both truncated at the signal. `metadataCheck` only screens date overlaps and omissions. It cannot certify that nobody viewed a period. Build the expected list independently from the ledger and include all data paths. `release` returns missing checks and cannot grant permission to scout or trade.

# Portable source

```javascript
function quantChecks(){
  "use strict";
  function check(condition,message){if(!condition) throw new Error(message)}
  const avg = a=>a.reduce((s,x)=>s+x,0)/a.length;
  const finite = Number.isFinite;
  const uniq = a=>new Set(a).size===a.length;
  const idList = a=>a.slice().sort().join(",");
  const target = "Y1.1 Y1.2 Y2.1 Y2.2 Y2.3 Y3.1 Y3.2 Y3.3 Y3.4 Y3.5 I1.1 I1.2 I2.1 I2.2 I2.3 I3.1 X1.1 X1.2 X2.1 X2.2 X2.3 X3.1 X3.2 X3.3 R1.1 R1.2 R2.1 R2.2 R3.1 R3.2 R3.3 L1.1 L1.2 L1.3 L1.4 L1.5 L1.6 L1.7".split(" ").map(x=>"DOT-"+x);
  function intake(batch,md,log){
    const hs=batch.hypotheses;
    const ids=hs.map(h=>h.external_id);
    const found=Array.from(md.matchAll(/^- ([YIXRL]\d\.\d)(?=:| \(paper-derived\):)/gm),m=>"DOT-"+m[1]);
    check(batch.total_collected===38 && uniq(ids) && idList(ids)===idList(target) && idList(found)===idList(target),"registry mismatch");
    check(hs.every(h=>h.sources.some(s=>s.locator==="Quant Research "+h.external_id.slice(4)) && h.sources.every(s=>/^https:\/\//.test(s.url) && md.includes(s.url))),"locator or URL");
    check(hs.find(h=>h.external_id==="DOT-I3.1").concerns.some(s=>s.includes("built-in H-0001")),"check original idea");
    check(/39 hypotheses, 27 experiments, 52 runs, 5 datasets, 19 reviews/.test(log),"release counts");
    const rows=log.split(/\r?\n/);
    const passed=rows.filter(s=>/^tests\/.* PASSED\s+\[/.test(s)).length;
    const runs=rows.filter(s=>/^R-\d{4}\s+(original code:|reproduced)/.test(s));
    const expected=Array.from({length:52},(_,i)=>"R-"+String(i+1).padStart(4,"0"));
    check(idList(runs.map(s=>s.slice(0,6)))===idList(expected),"missing or duplicated replay line");
    const caught=rows.filter(s=>s.startsWith("CAUGHT ")).map(s=>s.slice(7).split("  by ")[0]);
    const missed=rows.filter(s=>s.startsWith("MISSED ")).map(s=>s.slice(7));
    return {sourceIDs:found.length,urls:new Set(hs.flatMap(h=>h.sources.map(s=>s.url))).size,
      builtIn:"H-0001",passed,replayLines:runs.length,
      currentSkipped:runs.filter(s=>s.includes("current code: not run")).map(s=>s.slice(0,6)),
      currentChanged:runs.filter(s=>/except for|headline values changed/.test(s)).map(s=>s.slice(0,6)),
      caught:new Set(caught).size,unresolvedMutants:missed.filter(x=>!caught.includes(x))};
  }
  // OLS with intercept, diagnostic guard only. Retain production HAC for eligible data.
  function regression(x,y){
    const n=x.length;
    check(n===y.length && n>2 && x.every(finite) && y.every(finite),"unaligned or invalid");
    const bad=reason=>({reason,t:null,p:null});
    if(x.every((a,i)=>a===y[i])) return bad("identical");
    const mx=avg(x),my=avg(y);
    const dx=x.map(v=>v-mx),dy=y.map(v=>v-my);
    const xx=avg(dx.map(v=>v*v));
    if(x.every(v=>v===x[0]) || !finite(xx) || xx<=0) return bad("rank");
    const b=avg(dx.map((v,i)=>v*dy[i]))/xx;
    const rms=Math.sqrt(avg(dy.map((v,i)=>(v-b*dx[i])**2)));
    const scale=Math.max(...y.map(Math.abs),Math.abs(b)*Math.max(...x.map(Math.abs)));
    if(!finite(rms)||!finite(scale)) return bad("numeric");
    if(rms<=64*Number.EPSILON*scale) return bad("zero_or_unresolved_variance");
    return {reason:"estimate_se_separately",slope:b,alpha:my-b*mx,rms};
  }
  // One long-only account, flat start. Quantities in INTEGER lots.
  // marks and positive NAV measured at minute start. Fills happen within minute.
  function exposure(rows){
    check(rows.length>0,"empty path");
    let q=0,completed=0,opened=0,attempts=0,stale=0;
    const weights=[];
    rows.forEach(({minute,price,nav,lot,limit,fills,orders,carried},i)=>{
      check(Number.isSafeInteger(minute)&&(!i||minute===rows[i-1].minute+1),"missing minute");
      check([price,nav,lot].every(v=>finite(v)&&v>0)&&lot===rows[0].lot,"mark");
      check(Number.isSafeInteger(limit)&&limit>=0&&Number.isSafeInteger(orders)&&orders>=0&&typeof carried==="boolean","fields");
      stale+=Number(carried); attempts+=orders;
      const w=q*lot*price/nav;
      check(finite(w),"exposure"); weights.push(w);
      let gross=0;
      for(const z of fills){
        check(Number.isSafeInteger(z)&&z!==0&&!carried,"bad fill");
        gross+=Math.abs(z); check(gross<=limit,"gross cap");
        if(!q&&z>0) opened++;
        q+=z; check(Number.isSafeInteger(q)&&q>=0,"inventory");
        if(!q) completed++;
      }
    });
    return {weights,mean:avg(weights),completed,opened,attempts,stale,remaining:q};
  }
  function matched(weights,asset,cash){
    check(weights.length>0 && weights.length===asset.length && asset.length===cash.length,"length");
    return weights.map((w,i)=>{
      check([w,asset[i],cash[i]].every(finite)&&w>=0&&w<=1,"long-only weight");
      return w*asset[i]+(1-w)*cash[i];
    });
  }
  // One row per decision interval. Do not hand in later prices.
  function month(closes){
    const c=closes.slice(-12);
    check(c.length===12&&c.every(x=>finite(x)&&x>0),"signal history");
    return Number(c[11]>avg(c));
  }
  function matchWeight(rule,spy){
    check(rule.length===spy.length&&rule.length>=60,"paired history");
    const sd=a=>{
      const b=a.slice(-60);check(b.every(finite),"missing monthly return");
      const m=avg(b);return Math.sqrt(avg(b.map(r=>(r-m)**2)));
    };
    const s=sd(spy);check(s>0,"flat benchmark");
    return Math.min(1,sd(rule)/s);
  }
  function verdict(ddGain,growthGap,lowerDD,lowerGap,valid){
    if(valid!==true || ![ddGain,growthGap,lowerDD,lowerGap].every(finite)) return "ungradable";
    if(ddGain<0.05||growthGap< -0.015) return "miss";
    return lowerDD>0.05&&lowerGap> -0.015?"supports risk objective":"inconclusive";
  }
  function release(e){
    return ["zipHashes","reviewImport","historyIntact","ledgerCrosswalk","dataManifest","regression","fills","shiftCounts","benchmarks","reportLabels","fullSuite","independentReplay","macSmoke","studyLock","holdoutFence"].filter(k=>e[k]!==true);
  }
function metadataCheck(records,day,expectedIds){
  const iso=d=>typeof d==="string" && /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10)===d;
  if(!iso(day)||!expectedIds.length||new Set(expectedIds).size!==expectedIds.length)throw Error("invalid scope");
  const gaps=[], conflicts=[];
  for(const id of expectedIds){
    const subset=records.filter(r=>r.id===id);
    if(!subset.length) gaps.push(id);
  }
  for(const r of records){
    if(!expectedIds.includes(r.id)||!["linked","unrelated"].includes(r.scope)||!r.evidence||
       !iso(r.start)||!iso(r.end)||r.end<r.start){gaps.push(r.id); continue}
    if(r.scope==="linked"&&r.end>=day)conflicts.push(r.id);
  }
  return {gaps,conflicts,route:gaps.length||conflicts.length?"exclude":"independent review required"};
}
  return {metadataCheck,intake,regression,exposure,matched,month,matchWeight,verdict,release,target};
}
function selfTest(){
  const q=quantChecks(),done=[];
  function ok(name,condition){if(!condition)throw Error(name); done.push(name)}
  function rejects(name,fn){let bad=false;try{fn()}catch{bad=true}ok(name,bad)}
  const x=Array.from({length:760},(_,i)=>i%17-8);
  ok("760 identical",q.regression(x,x.slice()).t===null);
  ok("exact linear",q.regression(x,x.map(v=>3*v+2)).p===null);
  ok("flat X",q.regression(x.map(()=>1),x).reason==="rank");
  ok("roundoff",q.regression(x,x.map((a,i)=>a+1e-15*(i%3))).t===null);
  ok("real residual",q.regression(x,x.map((a,i)=>a+1e-6*(i%3))).rms>0);
  rejects("bad length",()=>q.regression(x,x.slice(2)));
  const path=[ [2],[3],[-1],[],[-4] ].map((fills,minute)=>({
    minute,price:10,nav:100,lot:1,limit:5,fills,orders:minute===0?1:0,carried:false
  }));
  const a=q.exposure(path);
  ok("minute inventory",a.weights.join()==="0,0.2,0.5,0.4,0.4");
  ok("partial average",a.mean===0.3&&a.completed===1&&a.remaining===0);
  ok("cash mix",Math.abs(q.matched(a.weights,x.slice(0,5).map(()=>.1),[0,0,0,0,0])[1]-.02)<1e-12);
  ok("open inventory",q.exposure(path.slice(0,4)).completed===0);
  ok("missed entry",q.exposure([{...path[0],fills:[]}]).opened===0);
  ok("shift count",q.exposure(path.map((v,i)=>({...v,fills:i===4?[2]:[]}))).completed===0);
  ok("flat round trip",q.exposure([{...path[0],fills:[1,-1,1,-1]}]).completed===2);
  rejects("gross volume",()=>q.exposure([{...path[0],fills:[3,-3]}]));
  rejects("oversell",()=>q.exposure([{...path[0],fills:[-1]}]));
  rejects("stale execution",()=>q.exposure([{...path[0],carried:true}]));
  rejects("gap",()=>q.exposure([path[0],path[2]]));
  rejects("short benchmark",()=>q.matched([-.1],[.02],[0]));
  ok("tie in cash",q.month(Array(12).fill(10))===0);
  ok("above",q.month([...Array(11).fill(10),11])===1);
  rejects("warmup",()=>q.month([1]));
  ok("half risk",q.matchWeight(x.map(v=>v/2),x)===.5);
  ok("no leverage",q.matchWeight(x.map(v=>2*v),x)===1);
  rejects("constant",()=>q.matchWeight(x,x.map(()=>1)));
  ok("miss",q.verdict(.08,-.02,.06,-.03,true)==="miss");
  ok("uncertain",q.verdict(.05,0,.04,-.01,true)==="inconclusive");
  ok("invalid",q.verdict(.10,0,.06,-.01,false)==="ungradable");
  ok("invalid missing metrics",q.verdict(null,null,null,null,false)==="ungradable");
  ok("incomplete comparison",q.verdict(null,0,.06,-.01,true)==="ungradable");
  ok("joint hurdle",q.verdict(.10,0,.06,-.01,true)==="supports risk objective");
  const rec={id:"sample",scope:"linked",start:"2001-01-01",end:"2002-01-01",evidence:"fixture"};
  ok("same day",q.metadataCheck([rec],rec.end,["sample"]).conflicts.length===1);
  ok("unknown record",q.metadataCheck([],rec.end,["sample"]).route==="exclude");
  ok("manual check",q.metadataCheck([rec],"2002-02-01",["sample"]).route==="independent review required");
  ok("closed by default",q.release({}).length===15&&q.release({macSmoke:"pass"}).length===15);
  return done;
}
selfTest();
```
