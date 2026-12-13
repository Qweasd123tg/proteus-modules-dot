import os,sys,io,contextlib,subprocess,json,hashlib,types
from pathlib import Path
from collections import Counter
parent=Path(__file__).resolve().parent
mod=parent/'Proteus-modules'
assert (mod/'Cargo.toml').is_file()
assert (mod/'package.py').is_file()
trace=mod/'trace'
def guard(event,args):
    if event=='subprocess.Popen':
        assert args[1][:2]==[sys.executable,str(mod/'package.py')] and args[2]==mod,args[:3]
    if event in ('os.system','os.exec','socket.connect','socket.getaddrinfo'):
        raise AssertionError(event)
sys.addaudithook(guard)
def wrapper(root):
    for name in ['sources','build_module','test']:
        sys.modules.pop(name,None)
    sys.path.insert(0,str(root/'scripts'))
    import test as runner
    sys.path.pop(0)
    assert runner.ROOT==root
    return runner
base=wrapper(parent/'replay'); new=wrapper(parent/'src')
scopes=['--test=capability_environment','--test=storage_launch','--test=session_ownership_slice','--test=session_writer_lock --test=storage_launch','--test=config_profiles','--test=module_swap','--lib','--bin=proteus','--test=model_process','--test=cli_dispatch','--test=permission_modes','--test=config_profiles --test=capability_environment','--test=model_process --test=cli_dispatch','--test=conf*']
prefix=['-p','proteus-core']
samples=[(prefix+scope.split()+tail,{},'ok',0) for scope in scopes for tail in ([],['--no-run'],['--','--no-run'])]
samples += [(a,{},'ok',0) for a in [['full'],['full','--no-run'],['full','--no-run','--offline','--locked'],['full','--no-run','--no-run'],['-p','proteus-module-protocol'],['-pproteus-core','--test','capability_environment','--offline','--','--nocapture'],['--package=proteus-core','--test','storage_launch'],['--help'],[]]]
for name in ['capability_environment','storage_launch','config_profiles','model_process']:
    args=prefix+['--test='+name]
    samples += [(args,{key:value},'ok',0) for key,value in [('PROTEUS_MODULES_SOURCE',str(mod)), ('PROTEUS_TEST_SESSION_STORAGE_MODULE',str(mod/'storage')),('PROTEUS_TEST_MODULE_BINARIES',json.dumps({'session-storage':str(mod/'прежний модуль')})),('PROTEUS_TEST_REFERENCE_MODULE',str(mod/'Cargo.toml')),('PROTEUS_TEST_REFERENCE_MODULE',str(mod/'absent')),('PROTEUS_MODULES_SOURCE',str(mod/'absent'))]]
for name in ['capability_environment','storage_launch','config_profiles']:
    args=prefix+['--test='+name]
    samples += [(args,{},mode,0) for mode in ('bad','missing','error')]+[(args,{},'ok',19)]
samples += [(prefix+['--lib'],{'PROTEUS_TEST_MODULE_BINARIES':s},'ok',0) for s in ('not-json','{}')]
def capture(runner,args,extra,mode,status):
    trace.write_text('')
    logs=[]
    synthetic={'HOME':str(parent/'tmp'),'PATH':'/fixture/tools','FAKE_MODE':mode,'LC_ALL':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1','NO_PROXY':'local,localhost','CARGO_BUILD_JOBS':'4','RUST_TEST_THREADS':'2',**extra}
    os.environ.clear(); os.environ.update(synthetic)
    runner.build=lambda *,env:logs.append(('reference',dict(env))) or str(mod/'reference')
    def cargo(cmd,*,cwd,env):
        assert cwd==runner.ROOT and cmd[:2]==['cargo','test']
        logs.append(('cargo',cmd,dict(env)))
        return status
    runner.subprocess.call=cargo
    runner.time=types.SimpleNamespace(monotonic=iter([0.,.125,.25,.375]).__next__)
    out,err=io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
        try:
            result=('exit',runner.main(list(args)))
        except (SystemExit,subprocess.CalledProcessError,json.JSONDecodeError,KeyError) as e:
            result=(type(e).__name__,str(e),getattr(e,'output',None))
    inv=[json.loads(line) for line in trace.read_text().splitlines()]
    assert len(inv)<=1
    return inv,logs,result,out.getvalue(),err.getvalue()
records=[]; kind=Counter(); outcomes=Counter()
for s in samples:
    x=capture(base,*s); y=capture(new,*s)
    assert x==y,(s,x,y)
    inv,logs,result,stdout,stderr=x
    if s[2]=='error':assert result[0]=='CalledProcessError' and 'exit status 7' in result[1] and not logs
    if s[2]=='bad':assert result[0]=='JSONDecodeError' and not logs
    if s[3]==19:assert result==('exit',19)
    if result[0]!='exit': assert not any(z[0]=='cargo' for z in logs)
    label='skipped' if not inv else inv[0][0][4] if '--package' in inv[0][0] else 'full'
    kind[label]+=1;outcomes[str(result[:2]) if result[0]=='exit' else result[0]]+=1
    records.append([s,x])
print('exact A/B pairs',len(records),dict(kind),dict(outcomes))
print('SHA256 (synthetic pairs incl argv, env, cwd, fake package child, reference + cargo, output, error, exit; timer fixed)',hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest())

