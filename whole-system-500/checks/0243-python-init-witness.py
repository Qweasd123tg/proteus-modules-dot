import copy, hashlib, json, subprocess, sys
kind, old_worker, new_worker, old_runtime, new_runtime, dependencies = json.load(sys.stdin)
entries={
 "agent":("workflow","python_agent_loop","select_one"),
 "prepare":("hook","python_context_preparation","ordered_many"),
 "search":("tool","python_rg","ordered_many"),
 "tgrep":("tool","tgrep_search","ordered_many"),
}
if kind=="prepare":
 # Read actual slot/module literals from the pinned script; do not run it to discover.
 import ast
 constants={node.targets[0].id:node.value.value for node in ast.parse(old_worker).body
            if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and isinstance(node.value,ast.Constant)}
 entries[kind]=(constants["SLOT"],constants["MODULE_ID"],"ordered_many")
slot,module_id,composition=entries[kind]
def pack(req_id, params, rpc="2.0"):
 return {"jsonrpc":rpc,"id":req_id,"method":"initialize","params":params}
valid_binding={"slot":slot,"module_id":module_id,"contract_version":"v1","composition":composition,
               "module_config":{},"host_features":[]}
valid={"protocol_version":"proteus.component/v1","component_id":"проверка","exports":[valid_binding]}
def set_at(obj,path,value):
 d=copy.deepcopy(obj)
 t=d
 for key in path[:-1]:t=t[key]
 if value is MISSING:del t[path[-1]]
 else:t[path[-1]]=value
 return d
MISSING=object()
cases=[]
def add(label,params,ok=False,rpc="2.0",req_id="h:7:0"):
 cases.append((label,pack(req_id,params,rpc),ok))
add("ordinary",valid,True)
reversed_binding={k:valid_binding[k] for k in reversed(valid_binding)}
v=set_at(valid,("exports",0),reversed_binding)
v["_meta"]={"fixture/input":"synthetic only"}
add("normal permutation and metadata",list(reversed(v.items())) and dict(reversed(v.items())),True)
for label,path,value in (
  ("no exports",("exports",),[]),("exports wrong type",("exports",),{}),
  ("binding wrong type",("exports",0),None),("ordinary unknown slot",("exports",0,"slot"),"other"),
  ("ordinary mismatched module",("exports",0,"module_id"),"other"),
  ("different contract",("exports",0,"contract_version"),"v2"),
  ("different composition",("exports",0,"composition"),"none"),
  ("no contract field",("exports",0,"contract_version"),MISSING),
  ("not a list of host features",("exports",0,"host_features"),None),
  ("duplicate host feature",("exports",0,"host_features"),["fixture","fixture"]),
  ("single benign feature",("exports",0,"host_features"),["fixture"]), 
  ("invalid peer protocol",("protocol_version",),"v2"),
  ("empty display id",("component_id",), " "),
  ("config value is not mapping",("exports",0,"module_config"),5),
 ):
  add(label,set_at(valid,path,value),label=="single benign feature")
extra=set_at(valid,("exports",0,"module_config"),{
 "agent":{"system_instructions":"Unrelated synthetic literal"},
 "prepare":{"trigger_messages":7},
 "search":{"fixture":"not part of reply"},
 "tgrep":{"index_path":"/synthetic-not-opened"},
}[kind])
add("known nonempty config, never advertised",extra,True)
add("normal invalid config",set_at(valid,("exports",0,"module_config"),
                                  {"agent":{"max_tool_rounds":0},"prepare":{"retain_user_turns":0},
                                   "search":False,"tgrep":{"index_path":""}}[kind]))
add("duplicate binding",set_at(valid,("exports",),[valid_binding,valid_binding]))
add("unsupported JSON-RPC version",valid,rpc="1.0")
add("noninitialize sequence",valid,req_id="h:7:2")
if kind=="search":
 second={**valid_binding,"slot":"context_provider"}
 add("dual accepted tool before context",set_at(valid,("exports",),[valid_binding,second]),True)
 add("dual accepted context before tool",set_at(valid,("exports",),[second,valid_binding]),True)
 add("second export wrong config",set_at(valid,("exports",),[valid_binding,{**second,"module_config":[]}]))

def worker(source,runtime):
 bootstrap=[
  "import sys,types",
  "for name, source in "+repr([("component_runtime",runtime),*dependencies])+":",
  " mod=types.ModuleType(name); sys.modules[name]=mod; mod.__file__='/fixture/'+name+'.py'",
  " exec(compile(source,mod.__file__,'exec'),mod.__dict__)",
  "d={'__name__':'_trusted_example_fixture','__file__':'/fixture/workers/worker.py'}",
  "s="+repr(source),
  "exec(compile(s,d['__file__'],'exec'),d)",
  "def deny(*args): raise AssertionError('invocation must not run in this fixture')",
  "sys.modules['component_runtime'].run_component(d['initialize'],deny)",
 ]
 return "\n".join(bootstrap)
old=worker(old_worker,old_runtime)
patched=worker(new_worker,new_runtime)
old_using_new_helper=worker(old_worker,new_runtime)
h=hashlib.sha256(); count=0; total=0; errors=0
for name,request,success in cases:
 wire=(json.dumps(request,ensure_ascii=False,separators=(",",":"))+"\n").encode()
 outputs=[subprocess.run([sys.executable,"-B","-c",src],input=wire,capture_output=True,timeout=8)
          for src in (old,patched,old_using_new_helper)]
 base=outputs[0]
 assert all((out.returncode,out.stdout,out.stderr)==(base.returncode,base.stdout,base.stderr) for out in outputs),name
 assert base.stderr==b""
 msg=json.loads(base.stdout)
 assert msg["id"]==request["id"]
 assert base.returncode==(0 if success else 2),(name,msg)
 if success:
  assert set(msg["result"])=={"protocol_version","component_id","exports"}
  expected=[{k:e[k] for k in ["slot","module_id","contract_version","composition"]}|
            {"module_features":[],"config_schema":None} for e in request["params"]["exports"]]
  assert msg["result"]["exports"]==expected
 else:
  errors+=1
  assert msg["error"]["code"]==-32602
 count+=1;total+=len(base.stdout);h.update(base.stdout)
print(kind,count,"exact original/new Python initialize pairs plus original-worker/new-helper compatibility;",
      errors,"same rejections;",total,"bytes;",h.hexdigest())
