"""Direct imports only; no launcher, Zig or build invocation."""
from pathlib import Path
import ast, tempfile, shutil, importlib, json, sys
base=Path(__file__).resolve().parent
def guard(event,args):
 if event.startswith(("subprocess.","os.exec","os.posix_spawn","os.system","socket.","urllib.")):raise AssertionError(event)
sys.addaudithook(guard)
def white(src):
 loops=[x for x in ast.walk(ast.parse((src/'test_release_runtime_paths.py').read_text())) if type(x)==ast.For and isinstance(x.iter,ast.Tuple)and any(getattr(v,'value','')=='terminal_toolchain'for v in x.iter.elts)]
 assert len(loops)==1
 return ast.literal_eval(loops[0].iter)
res={}
for variant in ('clean','stack'):
 b=base/variant/'before/scripts';a=base/variant/'after/scripts'
 old=white(b);new=white(a)
 assert len(old)==8 and len(new)==9 and new==old+("package_publication",)
 for src,ls,expected in ((b,old,'pass'),(a,old,'missing'),(a,new,'pass')):
  with tempfile.TemporaryDirectory(prefix='proteus launcher ',dir=base) as d:
   p=Path(d)/'desktop/scripts';p.mkdir(parents=True)
   for name in ls: shutil.copyfile(src/(name+'.py'),p/(name+'.py'))
   (p.parent/'Cargo.toml').write_text('[package]\nname = "proteus-native"\n')
   sys.path.insert(0,str(p))
   try:
    for k in new:assert k not in sys.modules,k
    runner=importlib.import_module('run')
    assert runner.__name__=='run' and Path(runner.__file__).parent==p
    assert 'terminal_toolchain'not in sys.modules
    assert not sys.modules['desktop_toolchain'].needs_ghostty(p.parent)
    try:
     importlib.import_module('terminal_toolchain')
     result='pass'
    except ModuleNotFoundError as e:
     assert e.name=='package_publication'
     result='missing'
    assert result==expected,(result,expected)
    if result=='pass':assert all(Path(sys.modules[k].__file__).parent==p for k in ls)
    res[f'{variant}/{src.parent.name}/{len(ls)}']=result
   finally:
    sys.path.pop(0)
    for k in new:sys.modules.pop(k,None)
print(res)
(base/'whitelist.json').write_text(json.dumps(res,indent=2)+'\n')