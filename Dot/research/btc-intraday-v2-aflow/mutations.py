from pathlib import Path
import tempfile,subprocess,sys,json,os
root=Path(__file__).resolve().parent
source=(root/"aflow.py").read_text(); tests=(root/"test_aflow.py").read_text()
mutants={
"future_receipt":("(inp.receipt<=inp.t)","(inp.receipt<=inp.t+10)"),
"nontrain_fit":('if np.any(mask & (inp.t>=90*DAY)):raise ValueError("not training-only")','if False:raise ValueError("not training-only")'),
"wrong_quantile":('np.quantile(x[:,1],.2,method="linear")','np.quantile(x[:,1],.8,method="linear")'),
"future_label_leak":("return good&inp.valid","return good&inp.valid&np.isfinite(inp.y)"),
"exit_fee_missing":("*(1-f)-(1+f)","-(1+f)"),
"selected_denominator":('"net_base":float(a.mean())','"net_base":float(a[res["signal_a"]].mean()) if res["signal_a"].any() else 0.'),
"severe_ignored":('and stats["severe_net"]>0','and True'),
"missing_gate":('or stats["coverage"]<.99','or False'),
}
out={}
for name,(old,new) in mutants.items():
    assert source.count(old)==1,(name,source.count(old))
    with tempfile.TemporaryDirectory(dir=root,prefix=".mutant-") as t:
        p=Path(t);(p/"aflow.py").write_text(source.replace(old,new));(p/"test_aflow.py").write_text(tests)
        r=subprocess.run([sys.executable,"-B","test_aflow.py"],cwd=p,text=True,capture_output=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
        out[name]={"exit":r.returncode,"caught":r.returncode!=0,"failure_lines":[x for x in r.stderr.splitlines() if "FAIL:" in x or "ERROR:" in x]}
print(json.dumps(out,indent=2))
raise SystemExit(0 if all(x["caught"] for x in out.values()) else 1)

