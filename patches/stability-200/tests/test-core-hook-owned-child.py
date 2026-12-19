
import base64,ctypes,json,os,queue,selectors,signal,subprocess,sys,threading,time,uuid
from pathlib import Path

COMMAND = Path(sys.argv[3]).read_text(encoding="utf-8")

# This fixture can adopt and reap the one privately created child when stock fails.
libc=ctypes.CDLL(None,use_errno=True)
if libc.prctl(36,1,0,0,0)!=0: raise OSError(ctypes.get_errno(),"fixture child subreaper")
PRELOAD="""
import { registerHooks } from "node:module";
const root = "file:///__proteus_owned_child_fixture__/";
const sources = CONTENTS;
registerHooks({
 resolve(specifier, context, nextResolve) {
  if (specifier.startsWith(root) || (context.parentURL?.startsWith(root) && specifier.startsWith("./"))) {
   const url = new URL(specifier,context.parentURL ?? root).href;
   if (Object.hasOwn(sources,url.slice(root.length))) return {url,shortCircuit:true};
  }
  return nextResolve(specifier,context);
 },
 load(url, context, nextLoad) {
  if (url.startsWith(root) && Object.hasOwn(sources,url.slice(root.length)))
   return {format:"module",source:sources[url.slice(root.length)],shortCircuit:true};
  return nextLoad(url,context);
 }
});
"""
ENTRY="""
import { runCommand } from "./command.mjs";
export default function setup(hooks) {
  hooks.on("before_stop", async (_event, ctx) => {
    const task = runCommand(process.execPath, ["-e", "setTimeout(() => {}, 8000)", hooks.config.token],
                            { name: "benign fixture" }, ctx);
    process.stderr.write("fixture hook waiting\\n");
    try { await task; }
    finally { process.stderr.write("fixture hook finalized\\n"); }
  });
  hooks.on("before_tool", () => undefined);
}
"""
def replay(source,expect_clean):
    sources={name:(source/name).read_text(encoding="utf-8")
             for name in ("worker.mjs","hooks.mjs","validation.mjs")}
    sources.update({"command.mjs":COMMAND,"entry.mjs":ENTRY})
    preload="data:text/javascript;base64,"+base64.b64encode(PRELOAD.replace("CONTENTS",json.dumps(sources)).encode()).decode()
    worker=subprocess.Popen(["node","--import",preload,"--input-type=module","-e",
            "await import('file:///__proteus_owned_child_fixture__/worker.mjs')"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    errors=[]
    error_reader=threading.Thread(target=lambda:errors.extend(worker.stderr),daemon=True)
    error_reader.start()
    token="proteus-local-cleanup-fixture-"+uuid.uuid4().hex
    owned=None
    def send(frame):
        worker.stdin.write(json.dumps({"jsonrpc":"2.0",**frame}).encode()+b"\n")
        worker.stdin.flush()
    def lookup_owned():
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            for entry in Path("/proc").iterdir():
                if not entry.name.isdigit(): continue
                try:
                    fields=(entry/"stat").read_text().split(") ",1)[1].split()
                    if int(fields[1]) != worker.pid: continue
                    command_line=(entry/"cmdline").read_bytes().split(b"\0")
                except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError):
                    continue
                if token.encode() in command_line:
                    return int(entry.name)
            time.sleep(0.01)
        raise AssertionError(f"fixture child did not start: {errors}")
    def invocation(index,kind):
        key=f"h:5:{index}"
        return {"id":key,"method":"hook.invoke","params":{
            "export":{"slot":"hook","module_id":"fixture"},
            "lineage":{"root_invocation_id":key,"parent_invocation_id":None,"depth":0},
            "params":{"event":{"event":kind},"attribution":{"execution_id":"fixture"},
                      "cwd":"/tmp","conversation":None}}}
    try:
        send({"id":"h:5:0","method":"initialize","params":{"protocol_version":"proteus.component/v1",
              "component_id":"bounded-process-fixture","exports":[{"slot":"hook","module_id":"fixture",
              "contract_version":"v1","composition":"ordered_many","host_features":[],
              "module_config":{"entry":"/__proteus_owned_child_fixture__/entry.mjs","settings":{"token":token}}}]}})
        with selectors.DefaultSelector() as sel:
            sel.register(worker.stdout,selectors.EVENT_READ)
            assert sel.select(3),errors
        assert json.loads(worker.stdout.readline())["result"]["component_id"]=="bounded-process-fixture"
        send(invocation(1,"before_stop"))
        owned=lookup_owned()
        worker.stdout.close()  # reader goes away independently of the write/input pipe
        send(invocation(2,"before_tool"))
        assert worker.wait(timeout=4)==1,worker.returncode
        error_reader.join(timeout=2)
        combined=b"".join(errors)
        assert b"fixture hook waiting\n" in combined,combined
        if expect_clean:
            assert b"fixture hook finalized\n" in combined and b"Unhandled 'error' event" not in combined,combined
            assert not Path(f"/proc/{owned}").exists(), ("private child still present",owned)
            print("fixed: owned direct command child reaped by worker before exit")
        else:
            assert b"fixture hook finalized\n" not in combined and b"EPIPE" in combined,combined
            assert os.waitpid(owned,os.WNOHANG)==(0,0),("private child not alive",owned)
            print("stock: owned direct command child still alive after worker EPIPE; fixture will kill/reap it")
    finally:
        if worker.poll() is None:
            worker.kill();worker.wait(timeout=3)
        if owned is not None:
            try: pid,_=os.waitpid(owned,os.WNOHANG)
            except ChildProcessError: pass # healthy worker already reaped its own child
            else:
                if pid==0:
                    os.kill(owned,signal.SIGTERM)
                    os.waitpid(owned,0)
        if not worker.stdin.closed:worker.stdin.close()
        if not worker.stdout.closed:worker.stdout.close()
        worker.stderr.close()

old, fixed = (Path(arg) for arg in sys.argv[1:3])
for attempt in range(3):
    replay(old,False)
    replay(fixed,True)

