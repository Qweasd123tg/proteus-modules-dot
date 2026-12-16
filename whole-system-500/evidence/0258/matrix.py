"""Offline Core build_module dispatch and in-tree unit gate; never run Cargo/Git/NPM."""
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import ast,hashlib,io,itertools,json,os,sys,types,unittest
from unittest.mock import patch
import subprocess
sys.dont_write_bytecode=True
base=Path(__file__).resolve().parent
deny=[]
def prohibit(event,args):
    if event.startswith(("subprocess.","socket.")) or event in ("os.fork","os.posix_spawn","os.system","os.exec","os.spawn"):
        deny.append(event)
        raise AssertionError(event)
sys.addaudithook(prohibit)
def gate(where):
    source=where/"scripts/build_module.py"
    program=ast.parse(source.read_text())
    assert isinstance(program.body[-1],ast.If)
    start=compile(ast.Module(program.body[:-1],type_ignores=[]),str(source),"exec")
    cli=compile(ast.Module([program.body[-1]],type_ignores=[]),str(source),"exec")
    fake=types.ModuleType("sources")
    def resolve(label):
        raise Reached(label)
    fake.resolve=resolve
    ns=dict(__name__="__main__",__file__=str(source))
    with patch.dict(sys.modules,{"sources":fake}):
        exec(start,ns)
    def observe(argv,real=False):
        actions=[]
        def traced(func):
            def wrap(*args,**kwargs):
                actions.append([func.__name__,args,kwargs])
                if real:
                    return func(*args,**kwargs)
                if func.__name__=="build":
                    return "reference-or-host"
            return wrap
        replacements={k:traced(ns[k])for k in ("build","build_packages")}
        out,err=io.StringIO(),io.StringIO()
        code=0
        with patch.dict(ns,replacements), patch.object(sys,"argv",["scripts/build_module.py",*argv]), redirect_stdout(out), redirect_stderr(err):
            try:
                exec(cli,ns)
            except SystemExit as e:
                code=e.code
            except Reached as e:
                code="resolve:"+str(e)
        return (code,out.getvalue(),err.getvalue(),actions)
    return observe
class Reached(Exception):
    pass
def tests(where):
    t=where/"scripts/test_build_module_paths.py"
    mod=types.ModuleType("synthetic_test");mod.__file__=str(t)
    exec(compile(t.read_text(),str(t),"exec"),vars(mod))
    result=unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromModule(mod).run(result)
    assert not result.errors and not result.failures and not result.skipped,(result.errors,result.failures)
    return result.testsRun
def cases():
    profiles=[(),("--profile","release","--target-dir","folder name"),("--target-dir=output-local","--profile=dev")]
    modes=[(),("--host",),("--ho",),("--bundle","path λ"),("--bundle=.",),("--bundle",""),("--bu=../release",),("--bundle=other","--bundle=final"),("--bundle=dir","--host"),("--host","--bundle=dir"),("--list",),("--bundle",),("--bundle","--list"),("--print-artifacts",),("--no",),("--help",),("--",),("--node",)]
    reuse=[(),("--no-build",),("--no-b",),("--no-build","--no-build")]
    nodes=[(),("--node-runtimes",)]
    return list(dict.fromkeys(cmd for p,m,r,n in itertools.product(profiles,modes,reuse,nodes)
                                for cmd in (p+m+r+n, n+r+m+p)))
for mode in ("clean","stack"):
    before,after=[base/mode/arm for arm in ("before","after")]
    assert tests(before)==7 and tests(after)==8
    a,b=gate(before),gate(after)
    help=a(("--help",))
    assert help==b(("--help",)) and help[0]==0 and "reuse recorded production artifacts with --bundle" in " ".join(help[1].split())
    default=a(("--no-build",),real=True); fixed=b(("--no-build",),real=True)
    assert default[0]=="resolve:modules" and default[3][0][0]=="build", default
    assert fixed[0]==2 and fixed[3]==[] and fixed[2].endswith("--no-build requires --bundle\n")
    stats=dict(same=0,changed=0,unchanged_errors=0,valid_bundle=0,valid_fresh=0,help=0)
    trace=hashlib.sha256()
    for argv in cases():
        x,y=a(argv),b(argv)
        assert not (len(x[3])>1 or len(y[3])>1)
        reached_fresh=bool(x[3] and x[3][0][0]=="build")
        ignored_reuse=reached_fresh and ("--no-build"in argv or "--no-b" in argv)
        if ignored_reuse:
            assert not x[3][0][2].get("host",False)
            assert x[0]==0 and y[0]==2 and y[1]=="" and y[3]==[] and y[2].endswith("--no-build requires --bundle\n"),(argv,x,y)
            stats["changed"]+=1
        else:
            assert x==y,(argv,x,y)
            stats["same"]+=1
            if x[0]:
                assert not x[3]
                stats["unchanged_errors"]+=1
            elif x[3]:
                stats["valid_fresh" if reached_fresh else "valid_bundle"]+=1
            else:
                assert "--help" in argv
                stats["help"]+=1
        trace.update(json.dumps((argv,x,y),default=str,sort_keys=True).encode()+b"\n")
    assert stats["valid_bundle"] and stats["changed"]
    for flags,message in [
        (("--node-runtimes","--no-build"),"--node-runtimes requires --bundle"),
        (("--host","--no-build"),"--no-build cannot select a fresh --host executable" if mode=="stack" else "unrecognized arguments: --host"),
        (("--host","--node-runtimes","--no-build"),"--node-runtimes requires --bundle" if mode=="stack" else "unrecognized arguments: --host"),
    ]:
        assert a(flags)==b(flags) and b(flags)[2].strip().endswith(message)
    for argv in [
        ("--bundle","stage","--node-runtimes","--profile","release"),
        ("--bundle","stage","--no-build","--node-runtimes"),
        ("--target-dir","target"),("--bundle","target/example-runtime")
    ]:
        x=b(argv);assert x[0]==0 and x[3] and x==a(argv)
    assert not deny
    print(sys.version.split()[0],mode,"stock=7/7->8/8",len(cases()),stats,trace.hexdigest(),default[0],"->",fixed[0],"forbidden",len(deny))
