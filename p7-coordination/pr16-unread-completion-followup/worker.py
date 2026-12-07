"""Closed local fixture for ordinary collaboration tools; no model or filesystem tools."""
import json
import os
import time
import uuid
from pathlib import Path
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

SPAWN = {"task_name":"probe","agent_type":"alpha","message":"fixture seed"}
NEXT = {"target":"/root/probe","message":"fixture continue"}
LATE = {"target":"/root/probe","message":"fixture rejected idle note"}
OPS = {"spawn_agent":SPAWN, "list_agents":{}, "wait_agent":{"timeout_ms":0},
       "followup_task":NEXT, "send_message":LATE}
ONE, TWO = "generation one, amber", "generation two, indigo"
ROOT = "P7 unread FIFO verified"
def check(value, msg):
    if not value: raise ProtocolError(str(msg))
def record(wd, name, data):
    with (Path(wd)/name).open("a",encoding="utf-8") as f:
        print(json.dumps(data),file=f)
def initialize(p):
    e,=p["exports"]
    ident=tuple(e[k] for k in ("slot","module_id","contract_version","composition"))
    check(p["protocol_version"]==PROTOCOL_VERSION and ident in {
          ("workflow","driver","v23","select_one"),("workflow","leaf","v23","select_one"),
          ("policy","gate","v2","select_one")},"unexpected fixture export")
    return {"protocol_version":PROTOCOL_VERSION,"component_id":p["component_id"],
      "exports":[{k:e[k] for k in ("slot","module_id","contract_version","composition")}|
                 {"module_features":[],"config_schema":None}]}
def policy(method,p):
    if method=="evaluate_visibility":
        allowed=p["tool_spec"]["name"] in OPS
    else:
        check(method=="evaluate","bad policy method")
        c=p["call"]; n=c["name"]
        allowed=n in OPS and c["args"]==OPS[n] and p["granted_permissions"]==[]
        record(p["cwd"],"gate.jsonl",{"op":n,"empty":p["granted_permissions"]==[],"allowed":allowed})
    return {"result":"Allow" if allowed else {"Deny":{"reason":"closed synthetic policy"}}}
def tool(c,t,name):
    call={"id":str(uuid.uuid4()),"name":name,"surface":"function","raw_arguments":None,"args":OPS[name]}
    r=c.host_call("host.tools.execute",{"task":t,"call":call})
    check(r["call_id"]==call["id"],"wrong correlation")
    if name=="send_message":
        check(not r["ok"] and "is idle; use followup_task" in str(r["error"]),r)
        return None
    check(r["ok"],r)
    return json.loads(r["output"])
def driver(c,t):
    def listed(gen):
        end=time.monotonic()+5
        while time.monotonic()<end:
            one,=tool(c,t,"list_agents")["agents"]
            if one["status"]=="completed" and one["generation"]==gen:
                check(one["path"]=="/root/probe",one)
                return one
            time.sleep(.03)
        raise ProtocolError("did not reach terminal generation")
    initial=tool(c,t,"spawn_agent")
    check(initial["path"]=="/root/probe" and initial["generation"]==1,initial)
    first=listed(1)
    tool(c,t,"send_message")
    check(listed(1)==first,"rejected send altered view")
    receipt=tool(c,t,"followup_task")
    check(receipt["delivery"]=="resumed" and receipt["turn_started"] is True and receipt["generation"]==2,receipt)
    second=listed(2)
    check(uuid.UUID(first["child_thread_id"])==uuid.UUID(second["child_thread_id"]),"lost handle")
    seen=tool(c,t,"wait_agent")
    check(seen["timed_out"] is False and [(a["generation"],a["summary"],a["status"]) for a in seen["agents"]]
          ==[(1,ONE,"completed"),(2,TWO,"completed")],seen)
    check(all(a["path"]=="/root/probe" and a["child_thread_id"]==first["child_thread_id"] for a in seen["agents"]),seen)
    empty=tool(c,t,"wait_agent"); check(empty["timed_out"] is True and empty["agents"]==[],empty)
    check(listed(2)==second,"wait changed latest generation")
    record(t["cwd"],"proof.jsonl",{"generations":[1,2],"summaries":[ONE,TWO],"second_wait_empty":True})
    return ROOT
def leaf(p):
    t=p["task"]; prompt=t["text"]
    texts=[v["payload"]["Text"]["text"] for m in p["history"] for v in m["parts"]
           if isinstance(v.get("payload"),dict) and "Text" in v["payload"]]
    if prompt=="fixture seed":
        phase=1;check(texts==["fixture seed"],texts);text=ONE
    else:
        phase=2;check(prompt=="fixture continue" or prompt.endswith("\nfixture continue"),prompt)
        check(texts[:2]==["fixture seed",ONE] and len(texts)==3 and texts[2]==prompt,texts);text=TWO
    conv=p["runtime"]["conversation"]
    record(t["cwd"],"leaf.jsonl",{"phase":phase,"pid":os.getppid(),"session":conv["session_id"],"thread":conv["thread_id"]})
    return text
def invoke(c,method,p):
    if c.export["module_id"]=="gate": return policy(method,p)
    check(method=="run","only run")
    text=leaf(p) if c.export["module_id"]=="leaf" else driver(c,p["task"])
    o={"text":text,"metadata":None}
    c.host_call("host.events.emit",{"event":{"TurnFinished":{"output":o}}})
    msg={"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"parts":[{
         "part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation","payload":{"Text":{"text":text}}}],
         "name":None,"tool_call_id":None,"metadata":None}
    return {"status":"success","result":{"output":o,"new_messages":[msg],"history_replacement":None,"compactions":[]}}
run_component(initialize,invoke)
