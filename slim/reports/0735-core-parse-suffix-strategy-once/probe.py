"""Stdio check for the shipped python_suffix worker, with an independent suffix oracle."""
import collections
import hashlib
import itertools
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
EXPORT = {"slot": "hook", "module_id": "python_suffix"}
OK_MANIFEST = {
    "protocol_version": "proteus.component/v1", "component_id": "python-suffix-fixture",
    "exports": [{**EXPORT,"contract_version":"v1","composition":"ordered_many",
                 "module_features":[],"config_schema":None}],
}
INIT = dict(jsonrpc="2.0",id="h:7:0",method="initialize")

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf-8")+b"\n"

class Worker:
    def __init__(self, file, work, trace, profile=False):
        self.trace, self.count = trace, 0
        args = [sys.executable,"-B",str(file)]
        if profile:
            args = [sys.executable,"-B",str(ROOT/"profile.py"),str(file)]
        self.proc = subprocess.Popen(args,cwd=work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,env={"HOME":str(work),"TMPDIR":str(work),"LANG":"C.UTF-8",
                                          "PATH":os.defpath,"PYTHONHASHSEED":"0"})
    def exchange(self, frame):
        inp=encode(frame)
        self.trace.update(inp)
        self.proc.stdin.write(inp)
        self.proc.stdin.flush()
        ready,_,_=select.select([self.proc.stdout],[],[],10)
        assert ready,("timeout waiting for worker",frame["id"])
        out=self.proc.stdout.readline()
        assert out.endswith(b"\n"),("missing frame",frame["id"],self.proc.poll())
        self.trace.update(out)
        value=json.loads(out)
        assert value["id"]==frame["id"] and value["jsonrpc"]=="2.0"
        return value
    def initialize(self, config, expected=None):
        body={**OK_MANIFEST,"exports":[{**EXPORT,"contract_version":"v1","composition":"ordered_many",
                                      "module_config":config,"host_features":[]}]}
        msg=self.exchange({**INIT,"params":body})
        wanted={"result":OK_MANIFEST} if expected is None else {
            "error":{"code":-32602,"message":expected}}
        assert msg=={"jsonrpc":"2.0","id":INIT["id"],**wanted},(config,msg,wanted)
    def invoke(self, event, expected, *, method="hook.invoke"):
        self.count+=1
        request_id=f"h:7:{self.count}"
        msg=self.exchange(dict(jsonrpc="2.0",id=request_id,method=method,params=dict(
            export=EXPORT,lineage=dict(root_invocation_id=request_id,parent_invocation_id=None,depth=0),
            params=dict(event=event,attribution=None,cwd=".",conversation=None))))
        wanted=({"error":{"code":-32602,"message":expected}} if isinstance(expected,str)
                else {"result":{"result":expected}})
        assert msg=={"jsonrpc":"2.0","id":request_id,**wanted},(event,msg,wanted)
    def finish(self, status):
        self.proc.stdin.close()
        real=self.proc.wait(timeout=10)
        assert real==status,(real,status)
        self.trace.update(f"exit={real}\n".encode())
        assert not self.proc.stdout.read()
        return self.proc.stderr.read()
    def __enter__(self):
        return self
    def __exit__(self,*exc):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)
        for fd in (self.proc.stdin,self.proc.stdout,self.proc.stderr):
            fd.close()

def message(i,name):
    role,scopes = {
        "e":("User",()), "u":("User",("conversation",)),
        "m":("User",("request","conversation")), "q":("User",("request",)),
        "c":("System",("request","request")), "r":("Assistant",("trace",)),
        "a":("Assistant",("conversation",)), "x":("Tool",("conversation","trace")),
    }[name]
    return dict(id=f"{i}-{name}",role=role,name="context" if name in "er" else None,
                parts=[dict(id=f"{i}-{j}",scope=scope,text="строка 🧵") for j,scope in enumerate(scopes)])

def make_event(source,candidate,*,prior_changed=False,request=None):
    return dict(event="before_context", input=dict(messages=source,request=request,
        token_estimate=0,window_tokens=8192,reason="ordinary fixture"),
        output=dict(messages=candidate,changed=prior_changed),
        target=dict(name="fixture"),model_capabilities=None)

def oracle(rows, trigger, keep, previous):
    def context_only(row):
        scopes=[part["scope"] for part in row["parts"]]
        return bool(scopes) and set(scopes)=={"request"}
    selected=[i for i,row in enumerate(rows) if row.get("role")=="User" and not context_only(row)]
    retained,end = rows,0
    if len(rows)<=trigger:
        reason="below_trigger_messages"
    elif not selected:
        reason="no_user_turn_boundary"
    else:
        anchors=selected[-keep:]
        cutoff=anchors[0]
        retained=([row for row in rows[:cutoff] if context_only(row)]+rows[cutoff:])
        end=len(anchors)
        reason=None if len(retained)<len(rows) else "suffix_would_not_reduce_history"
    if reason and previous:
        return {"action":"continue"}
    changed = reason is None
    meta={"strategy":"python_suffix"}
    if changed:
        meta["retained_user_turns"]=end
    summary=(f"Deterministic suffix compaction retained {end} recent user turns and dropped "
             f"{len(rows)-len(retained)} earlier messages.") if changed else None
    info=dict(messages=retained,user_message_replacements=[],changed=changed,
              summary=summary,token_estimate=None,original_token_estimate=None,trigger_tokens=None,
              summary_source="deterministic_suffix" if changed else None,
              skipped_reason=reason,metadata=meta)
    return {"action":"context_preparation","output":info}

def goodcases():
    alphabet="eumqcrxa"
    for size in (0,1,2,3):
        for code in itertools.product(alphabet,repeat=size):
            yield [message(i,n) for i,n in enumerate(code)]
    for symbols in ("acuceamuqexmca", "cqcqcqcqcrrrrrr", "c"*28+"xurem"*17,"q"*31+"u"*190+"x"*30):
        yield [message(i,n) for i,n in enumerate(symbols)]

def failures():
    input_request="ContextPreparationInput.request must be an object or null"
    canon="ContextPreparationInput.messages must contain canonical objects"
    parts="canonical message parts must be an array"
    scopes="canonical part scope must be conversation, request or trace"
    op="BeforeContext output must be a preparation candidate"
    valid={"role":"User","parts":[{"scope":"conversation"}]}
    bad_parts={"role":"User","parts":{}}
    bad_scope={"role":"User","parts":[{"scope":"unknown"}]}
    def test(src,dst,request=None):
        return make_event(src,dst,request=request)
    yield ({"event":"after_context","unchecked":"other declared hooks ignore payload"},{"action":"continue"})
    yield (None, "hook event must be an object")
    yield (["before_context"], "hook event must be an object")
    yield ({**test([],[]),"extra":1}, "BeforeContext fields mismatch: missing=[], unknown=['extra']")
    yield ({**test([bad_parts],{}),"input":None},op)
    yield ({**test([bad_parts],[]),"output":None},op)
    yield ({**test([bad_parts],[]),"output":{"not_messages":[]}},op)
    yield ({**test([],[]),"input":[]}, "ContextPreparationInput must be an object")
    v=test([bad_parts], [bad_scope])
    v["input"]["unknown"]="field"
    yield (v,"ContextPreparationInput fields mismatch: missing=[], unknown=['unknown']")
    v=test([],[])
    v["input"].pop("request")
    yield (v,"ContextPreparationInput fields mismatch: missing=['request'], unknown=[]")
    yield (test([bad_parts,0], [bad_scope], request=4), input_request)
    yield (test([bad_parts,0],[bad_scope]), canon)
    yield (test([bad_parts],[bad_scope]), parts)
    yield (test([bad_scope],[bad_parts]), scopes)
    yield (test(None,[bad_parts]), canon)
    yield (test([valid],[bad_parts,0]), canon)
    yield (test([valid],[bad_parts]), parts)
    yield (test([valid],[bad_scope]), scopes)
    yield (test([valid],[{"parts":[False]}]), scopes)
    yield (test([valid],[{}]), parts)
    v=test([valid],[bad_scope])
    v["output"]["changed"]=True
    yield (v,scopes)
    yield (test([bad_scope],[valid],request={}),scopes)

def suite(source, type_):
    worker=source/"examples/modules/context-preparation-process/prepare.py"
    trace=hashlib.sha256()
    reason_counts=collections.Counter()
    covered=collections.Counter()
    with tempfile.TemporaryDirectory(prefix="core-suffix-") as tmp:
        work=Path(tmp)
        if type_=="profile":
            with Worker(worker,work,trace,profile=True) as conn:
                conn.initialize({"trigger_messages":2,"retain_user_turns":1})
                for i in range(64):
                    rows=[message(0,"c"),message(1,"u"),message(2,"a"),message(3,"u")]
                    original=[message(10,"u")]
                    conn.invoke(make_event(original,rows),oracle(rows,2,1,False))
                stderr=conn.finish(0)
            print(json.loads(stderr))
            print(trace.hexdigest())
            return
        for raw,error in [
            (None,"initialize module_config must be an object"),
            ({"retains":1,"forces":True},"unknown compactor strategy fields: ['forces', 'retains']"),
            *[(dict(trigger_messages=value,retain_user_turns=0),
               "trigger_messages must be a positive integer") for value in (True,False,0,-1,2.5,None,[])],
            *[(dict(trigger_messages=1,retain_user_turns=value),
               "retain_user_turns must be a positive integer") for value in (True,False,0,-1,2.5,None,[])],
        ]:
            with Worker(worker,work,trace) as conn:
                conn.initialize(raw,error)
                assert not conn.finish(2)
                covered['failed_init']+=1
        for config, trigger, keep in [({},12,2),({"trigger_messages":1,"retain_user_turns":1},1,1),
               ({"trigger_messages":3,"retain_user_turns":2},3,2),
               ({"trigger_messages":2,"retain_user_turns":4},2,4),
               ({"trigger_messages":32,"retain_user_turns":1},32,1),
               ({"trigger_messages":2**62,"retain_user_turns":2**63},2**62,2**63)]:
            with Worker(worker,work,trace) as conn:
                conn.initialize(config)
                covered['accepted_init']+=1
                for i,rows in enumerate(goodcases()):
                    before=rows if i%4==0 else [message(601,"q"),message(602,"u")]
                    previous=[False,True,None,{"changed_by_other_hook":True}][i%4]
                    event=make_event(before,rows,prior_changed=previous,
                                     request=None if i%5==0 else {"metadata":"invariant"})
                    expected=oracle(rows,trigger,keep,previous)
                    conn.invoke(event,expected)
                    covered["normal_invocations"]+=1
                    reason_counts[expected.get("output",{}).get("skipped_reason") or expected["action"]]+=1
                for event,error in failures():
                    conn.invoke(event,error)
                    covered["mixed_order_and_non_context"]+=1
                conn.invoke(make_event([],[]),"unknown method: 'unrelated'",method="unrelated")
                covered["other_method"]+=1
                assert not conn.finish(0)
    print(dict(covered),dict(reason_counts))
    print(trace.hexdigest())

if __name__=="__main__":
    suite(Path(sys.argv[1]).resolve(),sys.argv[2] if len(sys.argv)>2 else "native")
