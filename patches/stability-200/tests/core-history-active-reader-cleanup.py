import json, os, runpy, subprocess, sys, tempfile, threading, time, types
from pathlib import Path

before, after=map(lambda x:Path(x).resolve(),sys.argv[1:])
real_start=subprocess.Popen
procs=[]
def start(*args, **kw):
    proc=real_start(*args,**kw);procs.append(proc);return proc
def write_json(path, data): path.write_text(json.dumps(data))
def cleanup(owned, tree):
    for proc in owned:
        if proc.poll() is None: proc.kill()
        proc.wait(timeout=5)
class Metrics:
    def __init__(self,*_): pass
    def mark(self,*args,**kwargs): pass
    def sample(self): time.sleep(.20)
    def close(self): pass
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    launcher=root/"launcher.py"; launcher.touch(); launcher.chmod(0o755)
    sys.modules.update(fixtures=types.SimpleNamespace(HERE=root,write_json=write_json),
        launcher=types.SimpleNamespace(MANIFEST_ENV="FIXTURE_MANIFEST"),
        measurement=types.SimpleNamespace(Metrics=Metrics,Tree=lambda *a,**k:None,classifier=lambda _:None,
            cleanup=cleanup,save_partial=lambda _,__,failure:dict(status="failed" if failure else "passed",failure=failure)),
        proc_sampler=types.SimpleNamespace(abort_unobserved_group=lambda p:cleanup([p],None)))
    args=types.SimpleNamespace(driver=root/"driver",env=os.environ.copy(),peers=1,rounds=1,idle_seconds=0,
                               timeout=5,interval=0)
    for fixed,path in enumerate((before,after)):
        ns=runpy.run_path(path); fn=ns["run"]
        ns=fn.__globals__
        ns["overlap"]=lambda *a: {"test":True}
        ns["subprocess"]=types.SimpleNamespace(Popen=start,PIPE=subprocess.PIPE)
        for mode in ("clean","reader_error","thread_start"):
            case=root/f"{fixed}-{mode}"; case.mkdir()
            body='''#!/usr/bin/env python3
import pathlib,sys,time
time.sleep(.05)
pathlib.Path(sys.argv[1]).with_name("launcher.jsonl").write_text("{}"+chr(10))
print('{"phase":"done"}',flush=True)
'''
            if mode=="reader_error": body+="print('{truncated',flush=True)\n"
            if mode=="thread_start":
                body+="time.sleep(10)\n"
                class FailingThread(threading.Thread):
                    def start(self): raise RuntimeError("synthetic thread start refused")
                ns["threading"]=types.SimpleNamespace(Thread=FailingThread)
            else: ns["threading"]=threading
            args.driver.write_text(body); args.driver.chmod(0o755)
            try:
                result=fn(args,case,{"parent_config":"test","workspace":str(case),"entries":[]})
            except RuntimeError as e:
                assert mode=="thread_start" or (fixed and mode=="reader_error"),(path,mode,e)
                if fixed:
                    result=json.loads((case/"measurement.json").read_text())
                    assert result["status"]=="failed" and "model_overlap" not in result
                    assert procs[-1].poll() is not None
                else:
                    assert mode=="thread_start" and procs[-1].poll() is None
            else:
                assert result["status"]=="passed"
                assert mode=="clean" or (not fixed and mode=="reader_error")
            finally:
                cleanup([procs[-1]],None)
print("3 paired real driver-process scenarios: normal success, bad trailing frame refusal, and failed reader start reaps owned driver")
