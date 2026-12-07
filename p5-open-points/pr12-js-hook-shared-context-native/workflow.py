"""Native Core before-context callback fixture; no model/tool calls."""
from pathlib import Path
import hashlib
import json
import uuid
from component_runtime import PROTOCOL_VERSION, run_component

def initialize(params):
    row, = params["exports"]
    assert (row["slot"], row["module_id"], row["contract_version"], row["composition"]) == (
        "workflow", "context_probe", "v23", "select_one")
    return {"protocol_version":PROTOCOL_VERSION, "component_id":params["component_id"], "exports":[
        {key:row[key] for key in ("slot", "module_id", "contract_version", "composition")}
        | {"module_features":[], "config_schema":None}]}

def message(n, kind, text):
    return {"id": str(uuid.UUID(int=n+1)), "role": kind, "phase": None, "parts": [{
        "part_id":str(uuid.UUID(int=n+20001)), "provenance":"model" if kind=="Assistant" else "user", "scope":"conversation",
        "payload":{"Text":{"text":text}}}], "name":None, "tool_call_id":None, "metadata":None}

def invoke(peer, method, p):
    assert method=="run" and p["task"]["text"]=="fixture context test"
    rows=[message(i, "User" if i%2 else "Assistant", "observed facts · " * 3 + str(i)) for i in range(5000)]
    receipts=[]
    for reason in ("equal", "changed", "empty"):
        sent=rows if reason!="empty" else []
        response=peer.host_call("host.context.prepare", {"input":{"messages":sent, "request":None,
            "token_estimate":None, "window_tokens":None, "reason":reason}})
        output=response["output"]
        expected=sent[1:] if reason=="changed" else sent
        assert response["target"] is not None
        assert output["changed"]==(reason=="changed"), reason
        assert output["messages"]==expected, reason
        assert output["summary"]==("changed by preceding hook" if reason=="changed" else None), reason
        receipts.append({"reason":reason, "rows":len(output["messages"]), "changed":output["changed"],
            "revision":response["target"]["revision"], "serialized_output_sha256":hashlib.sha256(
                 json.dumps(output,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()})
    Path(__file__).with_name("workflow-receipt.json").write_text(json.dumps(receipts))
    out={"text":"same prepared context semantics", "metadata":None}
    peer.host_call("host.events.emit",{"event":{"TurnFinished":{"output":out}}})
    return {"status":"success","result":{"output":out,"new_messages":[message(5000,"Assistant",out["text"])],
        "history_replacement":None,"compactions":[]}}

run_component(initialize, invoke)
