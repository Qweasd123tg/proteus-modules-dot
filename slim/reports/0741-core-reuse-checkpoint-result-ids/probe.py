"""Offline Component v1 host for the actual Python example; no real tool execution."""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import uuid

ROOT=Path(__file__).resolve().parent
EXPORT={"slot":"workflow","module_id":"python_agent_loop"}
ATTRS={**EXPORT,"contract_version":"v1","composition":"select_one"}
TASK={"text":"summarize these inert fixture strings","cwd":"."}
HISTORY=[{"id":"user-turn","role":"User","parts":[{"scope":"conversation",
          "payload":{"Text":{"text":TASK["text"]}}}]}]
TOOL={"name":"fixture_echo","label":"an in-memory test reply"}
MODEL={"provider":"offline-host","model":"fixture"}
V4=re.compile(rb'(?<![0-9a-f])[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}(?![0-9a-f])')

def payload(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")+b"\n"

def assistant(n, calls):
    parts=([{"part_id":f"part-{n}-{i}","scope":"conversation","provenance":"model",
             "payload":{"ToolCall":{"call":call}}} for i,call in enumerate(calls)] if calls else [
        {"part_id":f"done-{n}","scope":"conversation","provenance":"model",
         "payload":{"Text":{"text":"fixture answer ✓"}}}
    ])
    return {"id":f"answer-{n}","role":"Assistant","parts":parts,
            "name":None,"tool_call_id":None,"metadata":None}

def expected_tool(result, binding):
    return {"id":binding["message_id"],"role":"Tool",
            "parts":[{"part_id":binding["part_id"],"provenance":"tool","scope":"conversation",
                      "payload":{"ToolResult":{"result":result}}}],
            "name":None,"tool_call_id":result["call_id"],"metadata":None}

class Connection:
    def __init__(self,file,work,trace,profile=False):
        self.trace, self.names, self.callback_id = trace, {}, 0
        args=[sys.executable,"-B",str(file)]
        if profile:
            args=[sys.executable,"-B",str(ROOT/"count_calls.py"),str(file)]
        self.proc=subprocess.Popen(args,cwd=work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,env={"PATH":os.defpath,"HOME":str(work),"TMPDIR":str(work),
                                          "LANG":"C.UTF-8","PYTHONHASHSEED":"0"})
    def normalize(self, data):
        def replace_uuid(match):
            source=match[0]
            ident=self.names.setdefault(source,len(self.names)+1)
            return f"<uuid:{ident}>".encode()
        self.trace.update(V4.sub(replace_uuid,data))
    def send(self,obj):
        msg=payload(obj)
        self.normalize(msg)
        self.proc.stdin.write(msg)
        self.proc.stdin.flush()
    def receive(self):
        ready,_,_=select.select([self.proc.stdout],[],[],8)
        assert ready,"worker response timeout"
        raw=self.proc.stdout.readline()
        assert raw.endswith(b"\n"),("worker produced no JSON line",self.proc.poll())
        self.normalize(raw)
        return json.loads(raw)
    def initialize(self, cap):
        req={"jsonrpc":"2.0","id":"h:7:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"offline-fixture","exports":[
            {**ATTRS,"module_config":{"max_tool_rounds":cap},"host_features":[]}]}}
        self.send(req)
        assert self.receive()=={"jsonrpc":"2.0","id":req["id"],"result":{
            "protocol_version":"proteus.component/v1","component_id":"offline-fixture",
            "exports":[{**ATTRS,"module_features":[],"config_schema":None}]}}
    def finish(self):
        self.proc.stdin.close()
        status=self.proc.wait(timeout=8)
        self.trace.update(f"exit={status}\n".encode())
        assert status==0
        assert not self.proc.stdout.read()
        return self.proc.stderr.read()
    def __enter__(self):
        return self
    def __exit__(self,*args):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=8)
        for stream in (self.proc.stdin,self.proc.stdout,self.proc.stderr):
            stream.close()

class Host:
    def __init__(self, tag, cap, context_count, batches, fault=None):
        self.tag,self.cap,self.batches,self.fault=tag,cap,batches,fault
        self.chunks=[{"path":f"fixture-{i}.txt","content":"ordinary context 🐙"} for i in range(context_count)]
        self.formatted_context=[]
        self.new=[]
        self.expected_transcript=list(HISTORY)
        self.gen_count=collections.Counter()
        self.calls=[]
        self.visible_ids=set()
        self.events=[]
        self.callbacks=[]
        self.bound={}
        self.stage=-1
        self.step=0
        self.aborted=False

    def check_id(self, value):
        assert uuid.UUID(value).version==4 and str(uuid.UUID(value))==value, value
        assert value not in self.visible_ids,("visible UUID repeated",value)
        self.visible_ids.add(value)

    def answer(self, method, params):
        self.callbacks.append(method)
        if method=="host.runtime.status":
            return {"cancelled":False,"queued_user_messages":[]}
        if method=="host.events.emit":
            key, = params["event"]
            self.events.append(key)
            return {}
        if method=="host.context.build":
            assert params=={"task":TASK}
            return {"chunks":self.chunks,"token_estimate":len(self.chunks)*20}
        if method=="host.tools.select":
            return {"output":{"tools":[TOOL]},"candidates":[]}
        if method=="host.model.stream.start":
            self.stage+=1
            self.step=0
            req=params["request"]
            steps=req["messages"]
            assert req["model"]==MODEL
            assert req["tools"]==([TOOL] if self.stage<self.cap else [])
            assert req["tool_choice"]==("Auto" if self.stage<self.cap else "None")
            if self.stage==0:
                self.formatted_context=steps[:len(self.chunks)]
                for ctx,chunk in zip(self.formatted_context,self.chunks,strict=True):
                    self.check_id(ctx["id"])
                    part,=ctx["parts"]
                    self.check_id(part["part_id"])
                    assert (ctx["role"],ctx["name"],part["scope"],part["provenance"],part["payload"])==(
                        "User","context","request","context_builder",{"Context":{"chunk":chunk}})
            want=self.formatted_context+self.expected_transcript
            assert steps==want, ("next-model canonical history",self.tag,self.stage,steps,want)
            return {"stream_id":f"fixture-model-{self.stage}"}
        if method=="host.model.stream.next":
            assert params=={"stream_id":f"fixture-model-{self.stage}"}
            n = self.batches[self.stage] if self.stage<len(self.batches) else 0
            self.calls=[{"id":f"{self.tag}/{self.stage}/{i}","name":"fixture_echo",
                         "args":{"text":f"result {i} для стандартного чата"}}
                        for i in range(n)]
            msg=assistant(self.stage,self.calls)
            if self.step==0:
                self.step=1
                return {"type":"message_completed","message":msg}
            assert self.step==1
            self.step=2
            self.new.append(msg)
            self.expected_transcript.append(msg)
            return {"type":"response","response":{"messages":[msg],"tool_calls":self.calls,
                "finish_reason":"ToolCalls" if self.calls else "Stop","usage":None,
                "end_turn":not self.calls,"provider_metadata":{}}}
        if method=="host.history.checkpoint":
            self.gen_count["checkpoints"]+=1
            assert params["history"]=={"new_messages":self.new,"history_replacement":None,"compactions":[]}
            assert params["preparation_target"] is None
            allowed=self.calls if self.stage<self.cap else []
            bindings=params["tool_results"]
            assert len(bindings)==len(allowed)
            for receipt,call in zip(bindings,allowed,strict=True):
                assert set(receipt)=={"execution_call","call_id","message_id","part_id"}
                assert (receipt["execution_call"],receipt["call_id"])==(call,call["id"])
                self.check_id(receipt["message_id"])
                self.check_id(receipt["part_id"])
                self.bound[call["id"]]=receipt
                self.gen_count["reservations"]+=1
            if self.fault=="checkpoint" and self.stage==1:
                self.aborted=True
                return None
            return dict(history={"new_messages":list(self.new),"history_replacement":None,"compactions":[]},
                        messages=list(self.expected_transcript),
                        revision=None if self.tag.endswith("noop") else self.stage+1)
        if method=="host.tools.execute_batch":
            self.gen_count["batches"]+=1
            assert self.stage<self.cap and self.calls
            assert params=={"task":TASK,"calls":self.calls}
            results=[]
            for i,call in enumerate(self.calls):
                allowed=(i%2==0 or not (self.stage%2))
                results.append(dict(call_id=call["id"],ok=allowed,
                    output=f"isolated reply {i} ✎" if allowed else "",
                    content=[],error=None if allowed else "fixture returned ordinary refusal",
                    metadata={"iteration":self.stage,"order":i}))
            if self.stage==1 and self.fault in {"wrong-count","wrong-order","wrong-entry"}:
                self.aborted=True
                if self.fault=="wrong-count":
                    return results[:-1]
                if self.fault=="wrong-order":
                    return results[::-1]
                return [0]+results[1:]
            for result in results:
                rendered=expected_tool(result,self.bound[result["call_id"]])
                self.new.append(rendered)
                self.expected_transcript.append(rendered)
                self.gen_count["results"]+=1
            return results
        raise AssertionError((self.tag,method,params))

    def run(self,conn,n):
        req_id=f"h:7:{n}"
        frame={"jsonrpc":"2.0","id":req_id,"method":"run","params":{
            "export":EXPORT,"lineage":{"root_invocation_id":req_id,"parent_invocation_id":None,"depth":0},
            "params":{"task":TASK,"history":HISTORY,"runtime":{
                "execution_id":"synthetic","conversation":{
                    "session_id":"fixture-session","thread_id":"fixture-thread","turn_id":"fixture-turn"},
                "model_ref":MODEL,"instructions":[],"intent":None,"continuation":None,
                "permission_mode":"normal","reasoning":None,"max_input_tokens":512,"model_context":None,
                "interrupted_turns":[],"model_timeout_ms":10,"context_timeout_ms":10,"workflow_timeout_ms":30,
            }}}}
        conn.send(frame)
        for i in range(200):
            res=conn.receive()
            assert res["jsonrpc"]=="2.0"
            if res["id"]==req_id:
                break
            conn.callback_id+=1
            assert res["id"]==f"m:7:{conn.callback_id}"
            assert res["params"]["invocation_id"]==req_id
            method=res["method"]
            result=self.answer(method,res["params"]["params"])
            if result is None and self.fault=="checkpoint":
                conn.send({"jsonrpc":"2.0","id":res["id"],"error":{"code":-32000,"message":"simulated host error"}})
            else:
                conn.send({"jsonrpc":"2.0","id":res["id"],"result":result})
        else:
            raise AssertionError(("host exceeded callback bound",self.tag))
        if self.fault:
            error_text={
                "wrong-count":"host.tools.execute_batch returned wrong result count",
                "wrong-order":"tool result order/call_id does not match request",
                "wrong-entry":"tool result order/call_id does not match request",
                "disabled":"model returned tool calls after tools were disabled",
                "checkpoint":"host.history.checkpoint: JSON-RPC -32000: simulated host error",
            }[self.fault]
            assert res["error"]=={"code":-32602,"message":error_text}, (self.tag,res)
            assert "TurnFinished" not in self.events
        else:
            out=dict(text="fixture answer ✓",metadata={"workflow":"python_agent_loop",
                "tool_rounds":len(self.batches),"context_chunks":len(self.chunks)})
            assert res["result"]=={"status":"success","result":dict(output=out,
                new_messages=self.new,history_replacement=None,compactions=[])},(self.tag,res)
            assert self.events==(["TaskReceived","ContextBuilt"]+
                ["ModelRequestPrepared","ModelResponseReceived"]*(len(self.batches)+1)+["TurnFinished"])
        assert len(self.visible_ids)==2*(len(self.chunks)+self.gen_count["reservations"])
        return self.gen_count

def candidates(cap):
    for x in range(3):
        for size in ((),(1,),(3,),(1,2),(3,2),(2,1,3)):
            if len(size)<=cap:
                for noop in ("","noop"):
                    yield (f"success-{x}-{size}-{noop}",x,size,None)
    if cap>1:
        for fault in ("wrong-count","wrong-order","wrong-entry","checkpoint"):
            yield (fault,2,(1,2),fault)
    yield ("disabled",1,(1,)*(cap+1),"disabled")

def main(root,profile=False):
    worker=root/"examples/modules/agent-worker/agent.py"
    trace=hashlib.sha256()
    counts = collections.Counter()
    with tempfile.TemporaryDirectory(prefix="core-bound-tool-") as tmp:
        work=Path(tmp)
        if profile:
            with Connection(worker,work,trace,profile=True) as conn:
                conn.initialize(3)
                counts=Host("profile",3,2,(3,2)).run(conn,1)
                assert counts=={"reservations":5,"results":5,"checkpoints":3,"batches":2}
                print(conn.finish().decode().strip())
        else:
            for cap in (1,2,3,5):
                with Connection(worker,work,trace) as conn:
                    conn.initialize(cap)
                    for n,(tag,ctx,calls,fault) in enumerate(candidates(cap),1):
                        host=Host(tag,cap,ctx,calls,fault)
                        counts.update(host.run(conn,n))
                        counts["runs"]+=1
                        counts["faults"]+=fault is not None
                        counts["callbacks"]+=len(host.callbacks)
                    assert not conn.finish()
    print(dict(sorted(counts.items())))
    print(trace.hexdigest())

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2 and sys.argv[2]=="profile")
