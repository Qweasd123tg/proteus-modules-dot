import ctypes, json, os, selectors, signal, subprocess, sys, time
from pathlib import Path

# Only reaps fixture children when exercising the old hung worker.
if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
    raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
stock, fixed = map(Path, sys.argv[1:3])
# Each path is a checkout's examples/modules directory. If reproducing
# with source files in isolated dirs, put the common Python files beside it.
data = {
    "component_directory": str(stock.resolve()),
    "stock": (stock / "tgrep-search/tool.py").read_text(),
    "fixed": (fixed / "tgrep-search/tool.py").read_text(),
    "backend": (stock / "tgrep-search/backend.py").read_text(),
}
assert data["backend"] == (fixed / "tgrep-search/backend.py").read_text()
if len(sys.argv) > 3:
    data["stacked_runtime_directory"] = str(Path(sys.argv[3]).resolve())
bootstrap = r'''
import json, os, signal, subprocess, sys, tempfile, threading, time, types

config=json.loads(sys.argv[1])
sys.dont_write_bytecode = True
sys.path.insert(0, config['component_directory'])
if config.get('stacked_runtime_directory'):
    sys.path.insert(0, config['stacked_runtime_directory'])
from component_runtime import InvocationContext
backend = types.ModuleType('backend')
backend.__file__ = '/fixture/examples/modules/tgrep-search/backend.py'
sys.modules['backend'] = backend
exec(compile(config["backend"], backend.__file__, 'exec'), backend.__dict__)

real_popen = subprocess.Popen
class FixtureSearch(real_popen):
    def __init__(self, args, **kwargs):
        assert args[0] == 'fixture-owned-search'
        # Real owned process, ordinary slow query that does not finish during shutdown.
        super().__init__([sys.executable, "-B", "-c", "import time; time.sleep(10)"], **kwargs)
        print(f"fixture-pid={self.pid}", file=sys.stderr, flush=True)
    def kill(self):
        if config["trigger"] in ("SIGTERM", "SIGINT") and threading.current_thread() is threading.main_thread():
            first = backend.probe_signals == 0
            backend.probe_signals += 1
            if first:
                # Deterministic timestamp for an external TERM that can arrive
                # naturally at this instruction, with backend.stop's lock held.
                print("fixture-terminating", file=sys.stderr, flush=True)
                # Wait here so the supervising harness can deliver a real OS signal.
                # Poll instead of blocking: Python dispatches a process-wide
                # signal handler on its main thread even if the OS first
                # delivered it to a different thread.
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    time.sleep(0.002)
        return super().kill()
backend.probe_signals=0
subprocess.Popen=FixtureSearch
# Genuinely inherited real stderr file descriptor, no host FS writes in this sandbox.
tempfile.TemporaryFile=lambda *args, **kwargs: os.fdopen(os.memfd_create('tgrep-stderr',os.MFD_CLOEXEC), **kwargs)
register=InvocationContext.on_cancel
def on_cancel(self, callback):
    register(self, callback)
    print("fixture-registered",file=sys.stderr,flush=True)
InvocationContext.on_cancel=on_cancel
filename='/fixture/examples/modules/tgrep-search/tool.py'
exec(compile(config["tool"],filename,'exec'),{'__name__':'__main__','__file__':filename})
'''
def proc_exists(pid):
    return os.path.exists(f"/proc/{pid}")

def run(fixed, trigger):
    config=dict(data, tool=data["fixed"] if fixed else data["stock"], trigger=trigger)
    proc=subprocess.Popen([sys.executable,"-B","-c",bootstrap,json.dumps(config)],
                           stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    owned=None
    buf={proc.stdout:b'', proc.stderr:b''}
    def receive(stream):
        deadline=time.monotonic()+3
        with selectors.DefaultSelector() as poll:
            poll.register(stream,selectors.EVENT_READ)
            while b'\n' not in buf[stream]:
                if not poll.select(max(0,deadline-time.monotonic())):
                    raise TimeoutError("no worker data")
                fresh=os.read(stream.fileno(),65536)
                if not fresh:
                    raise EOFError(buf[stream])
                buf[stream]+=fresh
        line,buf[stream]=buf[stream].split(b'\n',1)
        return line.decode()
    def send(payload):
        proc.stdin.write((json.dumps(dict(jsonrpc="2.0", **payload))+"\n").encode())
        proc.stdin.flush()
    def invoke(identifier, method, params):
        send({"id": identifier, "method": method,"params":{
              "export":{"slot":"tool","module_id":"tgrep_search"},
              "lineage":{"root_invocation_id":identifier,"parent_invocation_id":None,"depth":0},
              "params":params}})
    try:
        send({"id":"h:1:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"fixture-slow-search",
            "exports":[{"slot":"tool","module_id":"tgrep_search","contract_version":"v1",
                        "composition":"ordered_many","host_features":[],
                        "module_config":{"binary":"fixture-owned-search"}}]}})
        manifest=json.loads(receive(proc.stdout))
        assert manifest["result"]["exports"][0]["module_id"]=="tgrep_search",manifest
        invoke("h:1:1","invoke",{
           "call":{"id":"call","name":"search","args":{"query":"ordinary local search"},
                   "surface":"function","raw_arguments":None},
           "cwd":"/tmp","attribution":{"execution_id":"fixture","agent":None},"skills":{"disabled":[]}})
        marker=receive(proc.stderr)
        assert marker.startswith("fixture-pid="),marker
        owned=int(marker.split("=",1)[1])
        assert receive(proc.stderr)=="fixture-registered"
        assert proc_exists(owned)
        send({"method":"$/cancelRequest","params":{"invocation_id":"h:1:1","cause":"shutdown"}})
        if trigger=="normal":
            result=json.loads(receive(proc.stdout))
            assert result.get("id")=="h:1:1" and result["error"]["code"]==-32800,result
            assert not proc_exists(owned),owned
            invoke("h:1:2","list",None)
            assert json.loads(receive(proc.stdout))["result"]["result"][0]["spec"]["name"]=="search"
            proc.stdin.close()
            assert proc.wait(timeout=1)==0
            return "canceled, reaped, sibling OK, EOF=0"
        assert receive(proc.stderr)=="fixture-terminating"
        os.kill(proc.pid, getattr(signal, trigger))
        start=time.monotonic()
        try:
            status=proc.wait(timeout=0.45)
        except subprocess.TimeoutExpired:
            assert not fixed and proc_exists(owned)
            return "worker hung, owned child still alive"
        assert fixed and status==143 and not proc_exists(owned),(status,owned,proc_exists(owned))
        return f"worker status={status}, owned child reaped, elapsed={(time.monotonic()-start)*1e3:.1f}ms"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=2)
        if owned is not None and proc_exists(owned):
            os.kill(owned, signal.SIGKILL)
            assert os.waitpid(owned,0)[0]==owned
        for file in (proc.stdin,proc.stdout,proc.stderr):
            file.close()

for n in range(12):
    for trigger in ("SIGTERM","SIGINT","normal"):
        for fixed in (False,True):
            print(n+1,trigger,"green" if fixed else "red",run(fixed,trigger))
