"""Independent, non-effectful message-scope and checkpoint acceptance fixtures."""
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import sys
from copy import deepcopy

def load(file,alias):
    spec=importlib.util.spec_from_file_location(alias,file)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def row(ident,name,role,scopes):
    return {
        "id":ident,"name":name,"role":role,
        "parts":[{"id":f"{ident}-{i}","scope":scope,"payload":str(i)} for i,scope in enumerate(scopes)],
    }

def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

def run(layout):
    root=layout/"examples/modules"
    sys.path.insert(0,str(root))
    ckpt=load(root/"agent-worker/checkpoint.py","scope_checkpoint_fixture")
    prep=load(root/"context-preparation-process/prepare.py","scope_prepare_fixture")
    projection_baseline={"new_messages":[],"history_replacement":None,"compactions":[]}
    prior={"new_messages":[row("prior","possible name","Assistant",["conversation"])],
           "history_replacement":None,"compactions":[]}
    durable=[row("accepted-result",None,"Tool",["conversation"]),row("empty",None,"User",[])]
    extras=[row("context-A","not named context","Assistant",["request","request"]),
            row("mix","context","Tool",["request","trace"]),
            row("empty-X","context","User",[]),
            row("context-B",None,"Tool",["request"])]
    d=hashlib.sha256()
    counts={"canonical":0,"accepted_pairs":0,"noop_pairs":0,"ordinary_errors":0,"legacy_no_parts":0}
    for n in range(5):
        for scopes,name,role in itertools.product(
                itertools.product(("conversation","request","trace"),repeat=n),
                (None,"context"," model gate ","κ"), ("User","Assistant","Tool","System")):
            message=row("candidate",name,role,scopes)
            expected=(len(scopes)>0 and set(scopes)=={"request"})
            result=prep.is_context_message(message)
            assert result is expected
            assert prep.is_user_message(message) is (role=="User" and not expected)
            expected_context=extras[:1]+([message] if expected else [])+extras[-1:]
            original=extras[:2]+[message]+extras[2:]
            copy=deepcopy(original)
            for revision in (None,0,7):
                view={"history":projection_baseline,"messages":durable,"revision":revision}
                history,messages=ckpt.accept_checkpoint(view,original,prior)
                if revision is None:
                    assert history is prior and messages is original
                    counts["noop_pairs"]+=1
                else:
                    assert history is projection_baseline and messages==expected_context+durable
                    assert all(a is b for a,b in zip(messages,expected_context+durable,strict=True))
                    counts["accepted_pairs"]+=1
                assert original==copy
                d.update(encode([message,revision,result,[m["id"] for m in messages]]))
            counts["canonical"]+=1
    for extra in ({"id":"missing parts"},{"parts":None},{"parts":[]},{"parts":False},
                  {"parts":""},{"parts":[{}]},{"parts":[{"scope":"not a request"}]}):
        got=ckpt.accept_checkpoint({"history":projection_baseline,"messages":durable,"revision":1},
                                   [extras[0],extra,extras[-1]],prior)
        assert got==(projection_baseline,[extras[0],extras[-1],*durable])
        d.update(encode([extra,got]))
        counts["legacy_no_parts"]+=1
    # The strict compactor accessor retains its own private missing-field error;
    # the checkpoint's tolerant accessor must not start sharing that policy.
    for raw,message in [({}, "parts"),({"parts":[{}]},"scope")]:
        try:
            prep.is_context_message(raw)
        except KeyError as err:
            assert err.args==(message,)
            d.update(encode([raw,str(err)]))
            counts["strict_accessor"] = counts.get("strict_accessor",0)+1
        else:
            raise AssertionError("expected strict accessor refusal")
    assert prep.is_context_message({"parts":None}) is False
    for payload,expected in [
        ({"messages":None},"checkpoint accepted messages must be an array of canonical objects"),
        ({"messages":[1]},"checkpoint accepted messages must be an array of canonical objects"),
        ({"history":{**projection_baseline,"new_messages":False}},"checkpoint accepted history has invalid arrays"),
        ({"history":{**projection_baseline,"compactions":""}},"checkpoint accepted history has invalid arrays"),
        ({"history":{**projection_baseline,"history_replacement":"not an array"}},"checkpoint accepted replacement must be an array or null"),
        ({"revision":False},"checkpoint revision must be a nonnegative integer or null"),
        ({"revision":-1},"checkpoint revision must be a nonnegative integer or null"),
        ({"revision":"7"},"checkpoint revision must be a nonnegative integer or null"),
        ({"messages":{},"revision":-1},"checkpoint accepted messages must be an array of canonical objects"),
    ]:
        request={"history":projection_baseline,"messages":durable,"revision":0,**payload}
        try:
            ckpt.accept_checkpoint(request,extras,prior)
        except Exception as err:
            assert type(err).__name__=="ProtocolError" and str(err)==expected,(request,err)
            d.update(encode([payload,str(err)]))
        else:
            raise AssertionError("expected checkpoint fixture refusal")
        counts["ordinary_errors"]+=1
    print(sorted(counts.items()),d.hexdigest())

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
