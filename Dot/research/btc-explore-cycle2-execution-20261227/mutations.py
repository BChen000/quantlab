import types,sys,unittest,io
from pathlib import Path
src=Path('sensitivity.py').read_text()
mutants={
 'omit_buy_fee':('price*(1+f)','price'),
 'accept_stale':('if t-l[i]>U or t-e[i]>U:','if False:'),
 'ignore_depth_cap':('qty=min(want,cap)','qty=want'),
 'invent_exit':('else:c[\'completed\']+=1;done=True','else:c[\'completed\']+=1;done=True'), # replaced below
 'accept_future_clock':('(strict and e[i]>l[i]) or e[i]>=t','False'),
 'allow_ties':('if i and l[i]==l[i-1]:','if False:'),
}
mutants['invent_exit']=('if held<=1e-12 else None','if True else None')
for name,(old,new) in mutants.items():
 assert old in src
 m=types.ModuleType('sensitivity');m.__file__=str(Path('sensitivity.py').resolve());sys.modules['sensitivity']=m;exec(compile(src.replace(old,new),m.__file__,'exec'),m.__dict__)
 sys.modules.pop('test_sensitivity',None)
 t=__import__('test_sensitivity');s=io.StringIO();r=unittest.TextTestRunner(stream=s).run(unittest.defaultTestLoader.loadTestsFromModule(t))
 print(name,'CAUGHT' if not r.wasSuccessful() else 'SURVIVED')
