import copy,json,subprocess,sys
from pathlib import Path
if len(sys.argv) != 4:
    raise SystemExit('usage: python3 picker-metric-probe.py OLD_MODEL NEW_MODEL NAIVE_MODEL')
b, c, bad = (Path(p).resolve() for p in sys.argv[1:])
st = {"connected":True,"execution":{"active":None},"config":{
 "model":{"provider":"a","name":"m0000"},
 "model_options":[{"provider":("a" if n<512 else "b"),"name":f"m{n:04}","label":f"Model {n:04}"} for n in range(1024)],
 "session_settings":[
  {"id":"reasoning_effort","name":"Effort","control":{"type":"select","value":"effort:low","options":[{"value":"effort:low","name":"low"},{"value":"effort:high","name":"high"}]}},
  {"id":"model-option:a/example","name":"Custom","control":{"type":"select","value":{"a":1,"b":-0.0},"options":[{"value":{"a":1,"b":-0.0},"name":"custom"}]}}
 ]
}}
def data(**fields): return {"context":"w","session_dir":"/one",**fields}
def start(state):
 return [{"type":"hello","protocol":1,"features":["session.settings.v1","widgets.picker.v4","preferences.visual.v1"]}, 
  data(type="context",workspace="/tmp/proteus-fixture",window_visual={"revision":1,"preferences":{}}),
  data(type="session_snapshot",state=state),
  data(type="render",view="popup",surface="popup"),
  data(type="render",view="badge",surface="badge")]
def update(state):
 return data(type="session_update",update={"type":"state","state":state})
def act(action,sequence,value=None):
 return {"type":"action","view":"popup","action":action,"sequence":sequence,"value":value}
def fixture():
 return json.loads(json.dumps(st))
def run(bin,frames):
 raw=b"".join((json.dumps(x,separators=(",",":"))+"\n").encode() for x in frames)
 p=subprocess.run([bin],input=raw,capture_output=True,check=True)
 assert not p.stderr, p.stderr
 return p.stdout.splitlines(keepends=True)
base=start(st)
opened=[*base,act("models",1)]
before_open=run(b,opened)
assert b'"transition":"models"' in b''.join(before_open)
print("menus open",len(before_open))
metrics=[update({**st,"generation_metrics":{"output_tokens":i,"inference_ms":i}}) for i in range(1,33)]
old=run(b,opened+metrics); new=run(c,opened+metrics)
assert old[:len(before_open)]==before_open
assert new==old[:len(new)] or new[:len(before_open)]==before_open and set(new[len(before_open):]).issubset(set(old[len(before_open):]))
redraws=old[len(before_open):]
from collections import Counter
counts=Counter(json.loads(x)['type'] for x in redraws)
assert len(new)-len(before_open)==2
assert len(redraws)==64 and not (set(counts)-{"badge","view"})
print("metric-only:",len(metrics),"updates",len(redraws),"frames baseline, candidate",len(new)-len(before_open),", bytes",sum(map(len,redraws)), "->",sum(map(len,new[len(before_open):])),counts)
ordered=fixture()
o=ordered["config"]["session_settings"][1]["control"]
o["value"]={"b":0.0,"a":1}; o["options"][0]["value"]={"b":0.0,"a":1}
replacement=base+[update(ordered)]
old=run(b,replacement); new=run(c,replacement); v=run(bad,replacement)
assert old==new and len(v)<len(old)
assert b'"b":0.0,"a":1' in b''.join(new) and b'"b":0.0,"a":1' not in b''.join(v)
print("opaque object: exact order/sign and frames preserved; naive SDK key suppresses redraw",len(old),len(new),len(v))
signed=fixture()
o=signed["config"]["session_settings"][1]["control"]
o["value"]["b"]=0.0; o["options"][0]["value"]["b"]=0.0
replacement=base+[update(signed)]
assert run(b,replacement)==run(c,replacement)
assert len(run(bad,replacement))<len(run(b,replacement))
print("signed zero independent of key order: exact rendering retained")
for key,value in [("catalog_error","fixture catalog temporarily unavailable"),("model",{"provider":"a","name":"m0001"}),("model_options",[])]:
 state=fixture(); state["config"][key]=value
 frames=[*base,update(state)]
 assert run(b,frames)==run(c,frames),(key,run(b,frames)[-1],run(c,frames)[-1])
for value in ("_default","effort:high"):
 state=fixture(); state["config"]["session_settings"][0]["control"]["value"]=value
 frames=[*base,update(state)]
 assert run(b,frames)==run(c,frames)
busy=fixture(); busy["execution"]["active"]={"id":"active"}
off = {**st,"connected":False}
queued=[*start(busy),act("models",1),act("model",2,{"provider":"b","model":"m0700"}),update(off),update(st)]
saved=run(b,queued); received=run(c,queued)
assert saved==received
calls=[json.loads(x) for x in received if json.loads(x).get("type")=="set_session"]
assert len(calls)==1 and calls[0]["setting"]["value"]=={"provider":"b","model":"m0700"}, calls
print("catalog/model/default/effort + busy/disconnected/idle exact; one queued write")
