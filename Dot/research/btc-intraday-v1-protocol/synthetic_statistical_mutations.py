from pathlib import Path
import unittest, io
source=Path("synthetic_statistical_gate.py").read_text()
mutants=[
("permit split-crossing end","span.end<hi","span.end<=hi"),
("ignore Holm adjustment","(m-rank)*p","p"),
("drop missing-schedule guard","if set(out)!=ids:raise ValueError(\"missing scheduled attempt\")","if False:raise ValueError(\"missing scheduled attempt\")"),
("allow missing-net on unfilled","state in (\"cash\",\"miss\") and net!=0","False"),
("allow failed net endpoint","all(x is not None and x[\"lower\"]>margin for x,margin in endpoints)","any(x is not None and x[\"lower\"]>margin for x,margin in endpoints)"),
("ignore family count","if len(families)!=expected:raise ValueError(\"family count changed\")","if False:raise ValueError(\"family count changed\")")]
for label,a,b in mutants:
    assert source.count(a)==1,(label,source.count(a))
    ns={"__name__":"mutation_fixture"}
    # dataclasses needs module registration; avoid executing external input.
    import types,sys
    mod=types.ModuleType("mutation_fixture");sys.modules["mutation_fixture"]=mod
    exec(compile(source.replace(a,b),"<synthetic mutant>","exec"),mod.__dict__)
    result=unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromTestCase(mod.Tests))
    assert not result.wasSuccessful(),label
    print("CAUGHT:",label)
print("All 6 synthetic statistical mutations caught.")
