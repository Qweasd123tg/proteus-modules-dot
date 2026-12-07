"""Minimal positive-host exercise of the existing private Conversation JSON-RPC contract."""
import json

SLOT = "conversation_store_private"
MODULE = "sqlite"
COMPONENT = "e2d26-selected-conversation"
EXPORT = {"slot": SLOT, "module_id": MODULE}

class Client:
    def __init__(self, sink, read):
        self.sink, self.read, self.seq, self.binding = sink, read, 0, None

    def rpc(self, method, params):
        rid=f"h:7:{self.seq}"
        self.seq+=1
        if method != "initialize":
            params = dict(export=EXPORT, lineage={"root_invocation_id":rid,"parent_invocation_id":None,"depth":0}, params=params)
        self.sink(dict(jsonrpc="2.0",id=rid,method=method,params=params))
        result = self.read()
        assert result["jsonrpc"] == "2.0" and result["id"] == rid and "method" not in result
        return result

    def init(self, launch):
        self.binding=launch["binding"]
        export=dict(EXPORT,contract_version="v1",composition="select_one",host_features=[],module_config=launch)
        msg=self.rpc("initialize",dict(protocol_version="v3",component_id=COMPONENT,exports=[export]))
        res=msg["result"]
        assert res["component_id"]==COMPONENT and res["protocol_version"]=="v3"
        manifest,=res["exports"]
        for key in ("slot","module_id","contract_version","composition"):
            assert manifest[key]==export[key],key
        assert manifest["module_features"]==[]
        return res

    def request(self, operation):
        msg=self.rpc(SLOT+".request",dict(binding=self.binding,request=operation))
        assert "error" not in msg,"SDK request refused: "+str(msg.get("error"))
        value=msg["result"]
        assert value["binding"]==self.binding
        return value["response"]

def operation(record):
    op=record["op"]
    owner=record["owner"]
    body=record["payload"]
    wire=dict(op=op,owner=owner,body=body)
    if op in ("open","finish"):wire["predecessor"]=record["predecessor"]
    if op=="fact":wire.update(fact_id=record["fact_id"],prior_count=record["prior_count"])
    if op=="finish":wire.update(fact_count=record["prior_count"],next_history_revision=record["history_revision"])
    return wire

def check_ack(record, response):
    op=record["op"]
    assert response["result"]==dict(open="opened",fact="fact_stored",finish="finished")[op]
    if op=="open":
        assert response["owner"]==record["owner"] and response["predecessor"]==record["predecessor"]
    if op=="fact":
        assert response["owner"]==record["owner"] and response["fact_id"]==record["fact_id"]
        assert response["fact_count"]==record["prior_count"]+1
        digest=response["record_sha256"]
        assert isinstance(digest,str) and len(digest)==64 and int(digest,16)>=0
    if op!="finish":
        return {"ok":True}
    term=response["terminal"]
    rec=term["receipt"]
    assert rec["owner"]==record["owner"] and rec["predecessor"]==record["predecessor"]
    assert rec["current"]=={"session_seq":record["predecessor"]["session_seq"]+1,"history_revision":record["history_revision"]}
    assert term["body"]==record["payload"]
    return dict(ok=True,owner=rec["owner"],predecessor=rec["predecessor"],revision=rec["current"],payload=term["body"])
