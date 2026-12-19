import ast
import ctypes
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import types

DATA = {key: Path(path).read_text()
        for key, path in zip(("before","after","sampler"),sys.argv[1:4])}
# Designated synthetic grandchildren are always reaped by this fixture.
if ctypes.CDLL(None,use_errno=True).prctl(36,1,0,0,0)!=0:
    raise OSError(ctypes.get_errno(),"PR_SET_CHILD_SUBREAPER")
DRIVER = """
import subprocess,sys,time
p=subprocess.Popen([sys.executable,"-B","-c",sys.argv[2],sys.argv[1]],pass_fds=(int(sys.argv[1]),))
time.sleep(8)
"""
CHILD = """
import os,signal,sys,time
signal.signal(signal.SIGTERM,signal.SIG_IGN)
os.write(int(sys.argv[1]),f"{os.getpid()}\\n".encode())
time.sleep(8)
"""
sampler=types.ModuleType("proc_sampler")
exec(compile(DATA["sampler"],"proc_sampler.py","exec"),sampler.__dict__)

def state(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[0]
    except FileNotFoundError:
        return None

def run(variant, phase):
    parsed=ast.parse(DATA[variant])
    fn=next(x for x in parsed.body if getattr(x,"name",None)=="measure")
    scope=next(x for x in fn.body if isinstance(x,ast.With))
    preserve=lambda node: (isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name)
                          and node.targets[0].id=="start")
    cutoff=next(i for i,node in enumerate(scope.body) if preserve(node))
    exact_startup=compile(ast.Module(body=scope.body[:cutoff],type_ignores=[]),
                          "multi-agent/run.py","exec")
    descriptor,parent_descriptor=os.pipe()
    owned=None
    child=None
    def popen(command, **kwargs):
        nonlocal owned,child
        assert kwargs["start_new_session"] is True
        owned=subprocess.Popen([sys.executable,"-B","-c",DRIVER,str(parent_descriptor),CHILD],
                               pass_fds=(parent_descriptor,),**kwargs)
        ready=select.select([descriptor],[],[],2)[0]
        assert ready, "fixture child did not start"
        child=int(os.read(descriptor,128))
        assert os.getpgid(child)==owned.pid and os.getsid(child)==owned.pid
        return owned
    def tree(pid):
        assert pid==owned.pid
        if phase=="sampler":
            raise ValueError("synthetic /proc scan failed during initialization")
        return object()
    class FailingReader:
        def __init__(self, **kwargs):
            assert kwargs["daemon"] is True
        def start(self):
            raise RuntimeError("can't start new thread")
    env=dict(args=types.SimpleNamespace(driver="owned-fixture"),
        path="/unused-driver-argument",workspace="/tmp",env=os.environ,error=subprocess.DEVNULL,
        tree=None,Tree=tree,threading=types.SimpleNamespace(Thread=FailingReader),
        subprocess=types.SimpleNamespace(Popen=popen,PIPE=subprocess.PIPE),
        abort_unobserved_group=sampler.abort_unobserved_group)
    try:
        try:
            exec(exact_startup,env)
        except (ValueError,RuntimeError) as failure:
            if phase=="sampler":
                assert str(failure)=="synthetic /proc scan failed during initialization"
            else:
                assert str(failure)=="can't start new thread"
        else:
            raise AssertionError("startup should fail")
        if variant=="before":
            assert owned.returncode is None and state(owned.pid) not in (None,"Z")
            assert state(child) not in (None,"Z") and not owned.stdout.closed
        else:
            assert owned.returncode in (-signal.SIGTERM,-signal.SIGKILL)
            deadline=time.monotonic()+0.5
            while state(child) not in (None,"Z") and time.monotonic()<deadline:
                time.sleep(0.005)
            assert state(owned.pid) is None and state(child) in (None,"Z") and owned.stdout.closed
        print(variant,phase,"PASS",flush=True)
    finally:
        if owned is not None and owned.returncode is None:
            # Only our known group; do not poll first (the parent PID reserves it).
            os.killpg(owned.pid,signal.SIGKILL)
            owned.wait(timeout=2)
        if owned is not None:
            owned.stdout.close()
        if child is not None:
            assert os.waitpid(child,0)[0]==child
        os.close(descriptor); os.close(parent_descriptor)

for n in range(3):
    for phase in ("sampler","reader"):
        for variant in ("before","after"):
            run(variant,phase)

