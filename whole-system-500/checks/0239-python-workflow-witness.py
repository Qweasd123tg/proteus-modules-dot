import hashlib, io, json, os, select, subprocess, sys
before, after, modules = json.load(sys.stdin)
fixtures = [
 ("component_runtime", modules["component_runtime"]),
 ("canonical_messages", modules["canonical_messages"]),
 ("checkpoint", modules["checkpoint"]),
]
def encode(x): return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def inline_worker(source):
    # Real Python worker/component loop, loaded from the pinned sources without filesystem output.
    return "\n".join([
        "import itertools,sys,types,uuid",
        "counter=itertools.count(1)",
        "uuid.uuid4=lambda: uuid.UUID(int=next(counter))",
        "for name, source in "+repr(fixtures)+":",
        " mod=types.ModuleType(name); sys.modules[name]=mod",
        " mod.__file__='/synthetic/'+name+'.py'",
        " exec(compile(source,mod.__file__,'exec'),mod.__dict__)",
        "source="+repr(source),
        "exec(compile(source,'/synthetic/agent-worker/agent.py','exec'), {'__name__':'__main__','__file__':'/synthetic/agent-worker/agent.py'})",
    ])
init={"protocol_version":"proteus.component/v1","component_id":"synthetic-agent",
      "exports":[{"slot":"workflow","module_id":"python_agent_loop","contract_version":"v1",
                  "composition":"select_one","module_config":{"system_instructions":"fixture only","max_tool_rounds":4},"host_features":[]}]}
def message(id,role,text):
    return {"id":id,"role":role,"parts":[{"part_id":id+"/text","provenance":"user" if role=="User" else "model",
                                       "scope":"conversation","payload":{"Text":{"text":text}}}],"name":None,"tool_call_id":None,"metadata":None}
def regular_response(round, tools):
    role_message=message(f"m{round}","Assistant","Фикстура "+str(round))
    calls=[{"id":f"c{round}","name":"fixture","args":{"x":round},"surface":"function","raw_arguments":None}] if round<tools else []
    if calls: role_message["parts"].append({"part_id":f"m{round}/call","provenance":"model","scope":"conversation","payload":{"ToolCall":{"call":calls[0]}}})
    return {"messages":[role_message],"tool_calls":calls,"finish_reason":"ToolCalls" if calls else "Stop",
            "usage":None,"end_turn":not calls,"provider_metadata":{}}
def invoke(continuation, prior):
    anchor=message("current","User","Fixture history")
    working=[message("prev"+str(i),"Assistant","préalable "+str(i)) for i in range(prior)]
    return {"task":{"text":"Fixture only","cwd":"/synthetic"},
            "history":[anchor,*working] if continuation else [anchor],
            "runtime":{"execution_id":"fixture","conversation":{"session_id":"sess","thread_id":"thread","turn_id":"turn"},
                       "model_ref":{"provider":"synthetic","model":"none"},"instructions":[],"intent":None,
                       "continuation":{"attempt":2,"reason":"fixture","current_user_message_id":"current",
                                       "history":{"compactions":[],"history_replacement":[anchor] if prior>1 else None,"new_messages":working}} if continuation else None,
                       "permission_mode":"fixture","reasoning":None,"max_input_tokens":5000,"model_context":[],
                       "interrupted_turns":[],"model_timeout_ms":5000,"context_timeout_ms":5000,"workflow_timeout_ms":5000}}
def run(source, tools, mode, continuation, fault=None, prior=1):
    with subprocess.Popen([sys.executable,"-B","-c",inline_worker(source)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0) as child:
        trace=[]; state=invoke(continuation,prior); copies=[]; calls=0; slot=-1; part_seen=None; ctx_by_round=[]
        def send(x):
            child.stdin.write((encode(x)+"\n").encode())
        def receive():
            if not select.select([child.stdout],[],[],8)[0]: raise TimeoutError("missing component frame")
            line=child.stdout.readline()
            if not line: raise RuntimeError("unexpected EOF")
            trace.append(line)
            return json.loads(line)
        def reply(req, data=None, error=None):
            send({"jsonrpc":"2.0","id":req["id"],**({"result":data} if error is None else {"error":error})})
        send({"jsonrpc":"2.0","id":"h:1:0","method":"initialize","params":init})
        ready=receive(); assert ready["result"]["exports"][0]["module_id"]=="python_agent_loop"
        send({"jsonrpc":"2.0","id":"h:1:1","method":"run","params":{"export":{"slot":"workflow","module_id":"python_agent_loop"},
                 "lineage":{"root_invocation_id":"h:1:1","parent_invocation_id":None,"depth":0},"params":state}})
        for _ in range(100):
            req=receive()
            callback=req.get("method")
            if not callback:
                assert req["id"]=="h:1:1"; terminal=req; break
            params=req["params"]["params"]
            if callback=="host.runtime.status":
                reply(req,{"cancelled":False,"queued_user_messages":0})
            elif callback=="host.events.emit":
                reply(req,{})
            elif callback=="host.context.build":
                reply(req,{"chunks":[{"source":"example","path":None,"content":"Synthetic request note","render_mode":"verbatim"}],"token_estimate":2})
            elif callback=="host.tools.select":
                reply(req,{"output":{"tools":[{"name":"fixture"}]},"candidates":[]})
            elif callback=="host.model.stream.start":
                slot+=1
                part_seen=False
                roles=params["request"]["messages"]
                assert roles[0]["parts"][0]["scope"]=="request"
                assert sum(m.get("name")=="context" for m in roles)==1
                ctx_by_round.append(len(roles))
                reply(req,{"stream_id":f"fixture-{slot}"})
            elif callback=="host.model.stream.next":
                if not part_seen:
                    part_seen=True
                    reply(req,{"type":"message_completed","message":message("draft","Assistant","Frame before terminal")})
                elif fault=="model-error" and slot>=min(tools,1):
                    reply(req,{"type":"error","failure":{"message":"Synthetic model stopped"}})
                else:
                    reply(req,{"type":"response","response":regular_response(slot,tools)})
            elif callback=="host.history.checkpoint":
                p=params["history"]; all_new=p["new_messages"]
                assert list(p)==["new_messages","history_replacement","compactions"]
                assert all(msg.get("name")!="context" for msg in p["new_messages"])
                assert len(params["tool_results"])==(slot<tools)
                if fault=="checkpoint-denied" and slot>=min(tools,1):
                    reply(req,error={"code":-32000,"message":"Fixture checkpoint refused"})
                    continue
                # New decoded ordinary arrays on ACK; keys deliberately in a different wire order.
                replacement=[state["history"][0]] if (slot%2 or prior>1) else None
                accepted={"compactions":[{"name":"fixture","slot":slot}],"history_replacement":replacement,"new_messages":all_new}
                rev = None if mode=="no-revision" or mode=="mixed" and slot%2==0 else slot+1
                if fault=="revision-error" and slot>=min(tools,1): rev=True
                if fault=="bad-array" and slot>=min(tools,1): accepted["new_messages"]={"invalid":"fixture"}
                result_messages=[state["history"][0],*all_new]
                reply(req,{"history":accepted,"messages":result_messages,"revision":rev})
                if isinstance(accepted["new_messages"],list) and type(rev) in (int,type(None)): copies.append(len(all_new))
            elif callback=="host.tools.execute_batch":
                calls+=1
                reply(req,[{"call_id":call["id"],"ok":True,"output":"inert fixture tool"} for call in params["calls"]])
            else:
                raise AssertionError(f"unexpected validation route {callback!r}")
        else:
            raise AssertionError("worker did not complete")
        if fault is None:
            assert terminal["result"]["status"]=="success"
            assert calls==tools and len(ctx_by_round)==tools+1
            if mode=="accepted":
                assert terminal["result"]["result"]["compactions"]==[{"name":"fixture","slot":tools}]
                assert terminal["result"]["result"]["history_replacement"]==([state["history"][0]] if tools%2 or prior>1 else None)
            assert all(msg.get("name")!="context" for msg in terminal["result"]["result"]["new_messages"])
        else:
            assert terminal["error"]["code"]==-32602
        child.stdin.close()
        assert child.wait(timeout=8)==0
        assert child.stderr.read()==b""
        return trace,copies,calls
summ=hashlib.sha256(); cases=[]
for tools in (0,1,3):
 for cont in (False,True):
  for mode in ("no-revision","accepted","mixed"):
   cases.append((tools,mode,cont))
for mode in ("no-revision","accepted"):
 for fault in ("model-error","checkpoint-denied","revision-error","bad-array"):
  cases.append((1,mode,True,fault))
cases.extend((3,mode,True,None,251) for mode in ("no-revision","accepted","mixed"))
total=frames=avoided=0
for case in cases:
 a, b = run(before,*case), run(after,*case)
 assert a==b,case
 assert a[0]
 for line in a[0]: summ.update(line); total+=len(line); frames+=1
 avoided+=sum(a[1])
print(f"actual Python worker stdio paired {len(cases)}, {frames} equivalent frames, {total} byte-identical bytes, sha256 {summ.hexdigest()}, baseline executed reference-copy count from accepted-history sizes {avoided} -> 0 after checkpoint")
