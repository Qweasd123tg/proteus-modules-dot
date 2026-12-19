import json
import os
import selectors
import shutil
import subprocess
import sys
from pathlib import Path

before, after, hooks, validation = map(Path, sys.argv[1:5])
SOURCE = {"before": before.read_text(), "after": after.read_text(),
          "hooks": hooks.read_text(), "validation": validation.read_text()}
NODE=shutil.which("node")
assert NODE
BASE={
    "export":{"slot":"hook","module_id":"fixture"},
    "lineage":{"root_invocation_id":None,"parent_invocation_id":None,"depth":0},
}
LOADER = """
import { registerHooks } from "node:module";
const modules = JSON.parse(process.argv[1]);
registerHooks({
  resolve(specifier, context, nextResolve) {
    const cases = {
      "fixture:worker": "fixture:worker", "./hooks.mjs": "fixture:hooks",
      "./validation.mjs": "fixture:validation", "file:///fixture/entry.mjs": "fixture:entry",
    };
    if (Object.hasOwn(cases, specifier)) return { url: cases[specifier], shortCircuit: true };
    return nextResolve(specifier, context);
  },
  load(url, context, nextLoad) {
    if (Object.hasOwn(modules, url)) return { format: "module", source: modules[url], shortCircuit: true };
    return nextLoad(url, context);
  },
});
await import("fixture:worker");
"""
ENT = """
export default function setup(hooks) {
  hooks.on("before_tool", async ({ call }, ctx) => {
    switch (call.name) {
      case "bigint": return { action: "tool_arguments", args: { broken: 1n } };
      case "cyclic": {
        const value = {};
        value.self = value;
        return { action: "tool_arguments", args: value };
      }
      case "bad-diagnostic": {
        const failure = new Error("fixture failure");
        failure.data = { broken: 1n };
        throw failure;
      }
      case "good-diagnostic": {
        const failure = new Error("fixture failure");
        failure.data = { detail: "safe information" };
        throw failure;
      }
      case "local-unencodable-callback":
        try {
          await ctx.estimateModelInput({ value: 1n });
          throw new Error("callback payload should not have been accepted");
        } catch (failure) {
          if (!(failure instanceof TypeError)) throw failure;
        }
        return;
      case "roundtrip":
        await ctx.estimateModelInput({ ordinary: "request" });
        return;
      default: return {action: "tool_arguments", args: { hello: "сессия" }};
    }
  });
}
"""

class Worker:
    def __init__(self,variant):
        source=SOURCE[variant]+"\nprocess.stderr.write('fixture-pending=' + pending.size + '\\n');\n"
        modules={"fixture:worker":source, "fixture:hooks":SOURCE["hooks"],
                 "fixture:validation":SOURCE["validation"],"fixture:entry":ENT}
        self.p=subprocess.Popen([NODE,"--input-type=module","-e",LOADER,json.dumps(modules)],
                                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.lines=b""
        self.n=0
        self.send({"id":"h:7:0","method":"initialize","params":{
                   "protocol_version":"proteus.component/v1","component_id":"fixture-host",
                   "exports":[{"slot":"hook","module_id":"fixture","contract_version":"v1",
                               "composition":"ordered_many","host_features":[],
                               "module_config":{"entry":"/fixture/entry.mjs"}}]}})
        assert self.receive()["result"]["exports"][0]["module_id"]=="fixture"

    def send(self,obj):
        self.p.stdin.write((json.dumps({"jsonrpc":"2.0",**obj})+"\n").encode())
        self.p.stdin.flush()
    def receive(self):
        with selectors.DefaultSelector() as poll:
            poll.register(self.p.stdout,selectors.EVENT_READ)
            while b"\n" not in self.lines:
                if not poll.select(timeout=3):
                    raise TimeoutError("worker idle before wait")
                chunk=os.read(self.p.stdout.fileno(),65536)
                if not chunk:
                    raise EOFError()
                self.lines+=chunk
        raw,self.lines=self.lines.split(b"\n",1)
        return json.loads(raw)
    def invoke(self,kind):
        self.n+=1
        identifier=f"h:7:{self.n}"
        call={"id":"fixture-call","name":kind,"args":{},"raw_arguments":None}
        self.send({"id":identifier,"method":"hook.invoke","params":{
                   **BASE,"lineage":{**BASE["lineage"],"root_invocation_id":identifier},
                   "params":{"event":{"event":"before_tool","call":call},"cwd":"/tmp",
                             "conversation":None,"attribution":{}}}})
        return identifier
    def finish(self):
        self.p.stdin.close()
        status=self.p.wait(timeout=3)
        return status,self.p.stderr.read().decode(),self.lines+self.p.stdout.read()
    def cleanup(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(timeout=3)
        for stream in (self.p.stdin,self.p.stdout,self.p.stderr):
            stream.close()

def pair(variant,kind):
    worker=Worker(variant)
    try:
        bad=worker.invoke(kind)
        good=worker.invoke("ok")
        frames={}
        try:
            for _ in range(2):
                frame=worker.receive()
                frames[frame["id"]]=frame
        except EOFError:
            pass
        if variant=="before":
            assert worker.p.wait(timeout=3)==1 and bad not in frames,(kind,frames)
            stderr=worker.p.stderr.read().decode()
            assert "BigInt" in stderr or "circular structure" in stderr,stderr
        else:
            expected = "fixture failure" if kind=="bad-diagnostic" else "hook result is not JSON-serializable"
            assert frames[bad]=={"jsonrpc":"2.0","id":bad,"error":{"code":-32000,"message":expected}},frames
            assert frames[good]["result"]=={"result":{"action":"tool_arguments","args":{"hello":"сессия"}}},frames
            hello=worker.invoke("good-diagnostic")
            assert worker.receive()=={"jsonrpc":"2.0","id":hello,
                "error":{"code":-32000,"message":"fixture failure","data":{"detail":"safe information"}}}
            status,stderr,extra=worker.finish()
            assert status==0 and "fixture-pending=0" in stderr and not extra,(status,stderr,extra)
        print(variant,kind,"passed",flush=True)
    finally:
        worker.cleanup()

def callback_pair(variant):
    worker=Worker(variant)
    try:
        for _ in range(24):
            identifier=worker.invoke("local-unencodable-callback")
            assert worker.receive()=={"jsonrpc":"2.0","id":identifier,"result":{"result":{"action":"continue"}}}
        identifier=worker.invoke("roundtrip")
        callback=worker.receive()
        assert callback["method"]=="host.model.estimate_input" and callback["params"]["invocation_id"]==identifier,callback
        worker.send({"id":callback["id"],"result":{"tokens":1}})
        assert worker.receive()=={"jsonrpc":"2.0","id":identifier,"result":{"result":{"action":"continue"}}}
        identifier=worker.invoke("roundtrip")
        callback=worker.receive()
        worker.send({"method":"$/cancelRequest","params":{"invocation_id":identifier,"cause":"user"}})
        worker.send({"id":callback["id"],"result":{"tokens":1}})
        canceled=worker.receive()
        assert canceled["id"]==identifier and canceled["error"]["code"]==-32800,canceled
        identifier=worker.invoke("normal")
        assert worker.receive()["id"]==identifier
        status,stderr,extra=worker.finish()
        pending=24 if variant=="before" else 0
        assert status==0 and f"fixture-pending={pending}\n" in stderr and not extra,(status,stderr,extra)
        print(variant,"unencodable callback, sibling and cancel passed, pending=",pending,flush=True)
    finally:
        worker.cleanup()

for scenario in ("bigint","cyclic","bad-diagnostic"):
    for variant in ("before","after"):
        pair(variant,scenario)
for variant in ("before","after"):
    callback_pair(variant)

