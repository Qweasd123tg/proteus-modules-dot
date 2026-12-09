from pathlib import Path
import hashlib, importlib.util, json, sys, tempfile, tracemalloc
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import nullcontext
def load(path):
    spec=importlib.util.spec_from_file_location("buildcost", path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
for source in ('clean','tree'):
    mod=load(Path(source)/'examples/performance/build-cost/run.py')
    class Tree:
        def __init__(self,*args,**kwargs): pass
        def totals(self): return {}
    class Recorder:
        def mark(self,*args,**kwargs): pass
        def sample(self): pass
    class Proc:
        pid=1
        returncode=1
        def poll(self): return self.returncode
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        args=SimpleNamespace(output=Path(tmp),portable_flags=[],jobs=1,interval=.1)
        clock=[1.]
        def popen(*a,stdout,**kw):
            clock[0]+=3
            block=('tracing background build progress without compiling\n'*100).encode()
            for _ in range(1500): stdout.buffer.write(block)
            stdout.write("Compiling probe\n+ one two\n  Finished `dev` profile in 1s\n")
            stdout.flush()
            return Proc()
        path_open=Path.open
        def tracked_open(self,mode='r',*args,**kwargs):
            if self.name=='build.log' and mode=='r':
                clock[0]+=7 # Inject seven seconds of reporting after the fake child exits.
            return path_open(self,mode,*args,**kwargs)
        sampler=SimpleNamespace(Tree=Tree,Recorder=lambda *a:nullcontext(Recorder()))
        with patch.dict(sys.modules,proc_sampler=sampler),patch.object(mod.subprocess,'Popen',popen),patch.object(mod.time,'monotonic',lambda:clock[0]),patch.object(Path,'open',tracked_open):
            tracemalloc.start()
            result=mod.measure(args,1,{})
            _cur,peak=tracemalloc.get_traced_memory()
            tracemalloc.stop()
        evidence={k:result[k] for k in ('commands','compiled_packages','cargo_finished')}
        print(source, json.dumps(dict(observed_s=result['observed_wall_seconds'],log_bytes=(args.output/'run-01/build.log').stat().st_size,python_peak_bytes=peak,evidence=evidence)))
