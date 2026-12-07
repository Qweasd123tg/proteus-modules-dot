#!/usr/bin/env python3
"""Compare sealed standalone Plan binaries using ordinary synthetic v3 stdio."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

VERSION=b"proteus-plan-tool-module 0.1.0-alpha.3\n"
EXPORT={"slot":"tool","module_id":"plan_tool"}
EXEC="6e7d8fc3-fd46-4eee-93bd-ee2236a77400"
TOOL="update_plan"
FAILURE="plan entries must be {step, status: pending|in_progress|completed}: "

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def wire(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf-8")+b"\n"
def scratch(dirpath):
    dirs=(dirpath/"work",dirpath/"home",dirpath/"config",dirpath/"data",dirpath/"runtime",dirpath/"cache",dirpath/"state",dirpath/"tmp")
    for x in dirs: x.mkdir(mode=0o700)
    w,h,c,d,r,ca,s,t=map(str,dirs)
    return Path(w),dict(PATH="/usr/bin:/bin",HOME=h,TMPDIR=t,LANG="C",LC_ALL="C",TZ="UTC",
                       XDG_CONFIG_HOME=c,XDG_DATA_HOME=d,XDG_RUNTIME_DIR=r,XDG_CACHE_HOME=ca,XDG_STATE_HOME=s)

class Protocol:
    def __init__(self,exe,cwd,env):
        self.p=subprocess.Popen([str(exe)],cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,bufsize=0)
        self.pending=b""; self.n=0;self.raw={};self.classes={}
    def __enter__(self): return self
    def __exit__(self,*exc):
        if self.p.poll() is None and self.p.stdin is not None: self.p.stdin.close()
        try: self.p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.p.terminate(); self.p.wait(timeout=3)
        for f in (self.p.stdin,self.p.stdout,self.p.stderr): f.close()
    def line(self):
        limit=time.monotonic()+6
        while b"\n" not in self.pending:
            remain=limit-time.monotonic()
            need(remain>0 and select.select([self.p.stdout],[],[],remain)[0],"component stdout timeout")
            chunk=os.read(self.p.stdout.fileno(),4096)
            if not chunk:
                need(not self.pending,"truncated response"); return None
            self.pending+=chunk
            need(len(self.pending)<=64*1024,"unexpectedly large line")
        raw,self.pending=self.pending.split(b"\n",1)
        return raw+b"\n"
    def call(self,label,method,params):
        if method=="initialize":
            need(self.n==0 and not self.raw,"initialize must be the first frame")
            req_id="h:1:0"
        else:
            need("initialize" in self.raw,"not initialized")
            self.n+=1
            req_id=f"h:1:{self.n}"
            params=dict(export=EXPORT,lineage=dict(root_invocation_id=req_id,parent_invocation_id=None,depth=0),
                        params=params)
        self.p.stdin.write(wire(dict(jsonrpc="2.0",id=req_id,method=method,params=params)))
        raw=self.line()
        need(raw is not None,"no response to "+label)
        obj=json.loads(raw)
        need(obj.get("id")==req_id and obj.get("jsonrpc")=="2.0" and
             set(obj) in ({"id","jsonrpc","result"},{"id","jsonrpc","error"}),"callback/unsolicited/wrong frame on "+label)
        need(label not in self.raw,"duplicate fixture label")
        self.raw[label]=raw
        return obj
    def finish(self):
        self.p.stdin.close()
        need(self.line() is None,"extra output after final command")
        rc=self.p.wait(timeout=6); err=self.p.stderr.read()
        need(rc==0 and err==b"",f"component exit/status {rc}: {err[:400]!r}")

def init(sdk,config,offered):
    result=sdk.call("initialize","initialize",dict(protocol_version="v3",component_id="plan-wire-fixture",exports=[
        {**EXPORT,"contract_version":"v7","composition":"ordered_many","module_config":config,
         "host_features":offered}
    ]))["result"]
    need(result.get("protocol_version")=="v3" and result.get("component_id")=="plan-wire-fixture",
         "wrong component version or identity")
    need(result["exports"]==[{**EXPORT,"contract_version":"v7","composition":"ordered_many",
                             "module_features":[],"config_schema":{"fields":[]}}],"wrong public export schema")
    sdk.classes["initialize"]="manifest"

def unpack(sdk,label,method,value):
    obj=sdk.call(label,method,value)
    need("result" in obj and set(obj["result"])=={"result"},"missing ProcessModuleResponse wrapper on "+label)
    return obj["result"]["result"]

def catalog(sdk,label):
    listing=unpack(sdk,label,"list",None)
    need(len(listing)==1 and set(listing[0])=={"spec","model_visible","user_command"},"wrong public Plan catalog")
    [entry]=listing; spec=entry["spec"]
    need(entry["model_visible"] is True and entry["user_command"] is None and spec["name"]==TOOL
         and "At most one step can be in_progress at a time." in spec["description"]
         and spec["safety"]=="ReadOnly" and spec["supports_parallel_tool_calls"] is False and spec["timeout_ms"] is None
         and spec["surface"]=={"kind":"function","strict":False,"output_schema":None}
         and spec["metadata"]=={"category":"planning","hot":True,"tags":["plan","todo","steps","progress"],
                               "aliases":["todo list","task plan","update plan"]},"tool catalog semantics changed")
    schema=spec["input_schema"]
    need(schema["type"]=="object" and schema["required"]==["plan"] and schema["additionalProperties"] is False
         and schema["properties"]["explanation"]["type"]=="string","plan input schema changed")
    items=schema["properties"]["plan"]["items"]
    need(items["type"]=="object" and items["required"]==["step","status"] and items["additionalProperties"] is False
         and items["properties"]["status"]["enum"]==["pending","in_progress","completed"],"plan step schema changed")
    sdk.classes[label]="catalog"

def invoke_input(cwd,label,args,raw=None,name=TOOL):
    return dict(call=dict(id="fixture-"+label,name=name,args=args,surface="function",raw_arguments=raw),
                cwd=str(cwd),attribution=dict(execution_id=EXEC,agent=None),skills=dict(disabled=[],packages=[]))

def plan(sdk,cwd,label,args,raw=None):
    result=unpack(sdk,label,"invoke",invoke_input(cwd,label,args,raw=raw))
    expected=dict(call_id="fixture-"+label,ok=True,output="Plan updated",content=[],error=None,
                  metadata=dict(plan=args["plan"],explanation=args.get("explanation"),
                                **{step:sum(a["status"]==step for a in args["plan"])
                                   for step in ("completed","in_progress","pending")}))
    need(result==expected,"incorrect typed success for "+label)
    sdk.classes[label]="ok_tool_result"

def domain(sdk,cwd,label,args,diagnostic):
    result=unpack(sdk,label,"invoke",invoke_input(cwd,label,args))
    need(result.get("error","").startswith(FAILURE) and diagnostic in result["error"],
         "wrong domain validation diagnostic on "+label)
    expected=dict(call_id="fixture-"+label,ok=False,output="",content=[],error=result["error"],metadata={})
    need(result==expected,"domain refusal must be ordinary ToolResult, not an envelope failure")
    sdk.classes[label]="refused_tool_result"

def envelope(sdk,label,method,value,error):
    obj=sdk.call(label,method,value)
    v=obj.get("error")
    need(isinstance(v,dict) and v.get("code")==-32000 and v.get("message")==error
         and v.get("data") is None,"wrong module-envelope classification on "+label+": "+repr(obj)[:400])
    sdk.classes[label]="rpc_module_error"

def matrix(exe,cwd,env):
    version=subprocess.run([str(exe),"--version"],cwd=cwd,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=6)
    need((version.returncode,version.stdout,version.stderr)==(0,VERSION,b""),"public --version changed")
    combined={"--version":version.stdout}; classes={"--version":"cli"}
    variants=(("ordinary",{},["tool_terminal/v1"]),("ignored-config",{"synthetic_note":"ignored"},[]))
    for kind,config,offer in variants:
        with Protocol(exe,cwd,env) as sdk:
            init(sdk,config,offer)
            catalog(sdk,"list-initial")
            steps={"explanation":"  пояснение \n🙂","plan":[
                {"step":"Read \"fixture\" at C:\\repo\n","status":"completed"},
                {"step":"Review only local notes","status":"in_progress"},
                {"step":"Record final status","status":"pending"},
            ]}
            plan(sdk,cwd,"mixed",steps)
            if kind=="ordinary":
                plan(sdk,cwd,"empty",{"plan":[]})
                plan(sdk,cwd,"blank-step",{"plan":[{"step":"","status":"pending"}]})
                plan(sdk,cwd,"multiple-in-progress",{"plan":[{"step":"part A","status":"in_progress"},
                                                          {"step":"part B","status":"in_progress"}]})
                plan(sdk,cwd,"long",{"plan":[{"step":f"step {i}","status":"pending"} for i in range(21)]})
                plan(sdk,cwd,"decoded-not-raw",steps,raw='{"plan":[]}')
                domain(sdk,cwd,"unknown-status",{"plan":[{"step":"one","status":"done"}]},"unknown variant `done`")
                domain(sdk,cwd,"missing-step",{"plan":[{"status":"pending"}]},"missing field `step`")
                domain(sdk,cwd,"unknown-plan-field",{"plan":[{"step":"one","status":"pending","note":"synthetic"}]},
                       "unknown field `note`")
                domain(sdk,cwd,"unknown-argument",{"plan":[],"unknown":True},"unknown field `unknown`")
                envelope(sdk,"list-non-null","list",{},"tool list params must be null")
                envelope(sdk,"unknown-tool","invoke",invoke_input(cwd,"unknown-tool",{"plan":[]},name="missing_fixture"),
                         "tool module does not provide missing_fixture")
                parts=invoke_input(cwd,"missing-attribution",{"plan":[]})
                del parts["attribution"]
                envelope(sdk,"missing-attribution","invoke",parts,"missing field `attribution`")
                plan(sdk,cwd,"valid-after-refusals",steps)
            catalog(sdk,"list-final")
            sdk.finish()
            combined.update({kind+"/"+k:v for k,v in sdk.raw.items()})
            classes.update({kind+"/"+k:v for k,v in sdk.classes.items()})
    return combined,classes

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for side in ("before","after"):
        p.add_argument("--"+side,type=Path,required=True)
        p.add_argument("--"+side+"-sha256",required=True)
    p.add_argument("--scratch",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(); root=a.scratch.resolve(strict=True)
    need(shutil.disk_usage("/tmp").free>=562036736 and shutil.disk_usage(root).free>=2147483648,"disk guard")
    raw={}; classes={}; pins={}
    for side in ("before","after"):
        exe=getattr(a,side).resolve(strict=True)
        pin=getattr(a,side+"_sha256"); pins[side]=pin
        need(exe.is_file() and os.access(exe,os.X_OK) and sha(exe)==pin,"sealed binary mismatch: "+side)
        with exe.open("rb") as f: need(f.read(4)==b"\x7fELF","unsealed non-ELF: "+side)
    need(pins["before"]!=pins["after"],"same executable does not prove behavioral parity")
    with tempfile.TemporaryDirectory(dir=root,prefix="plan-stdio-") as name:
        d=Path(name); cwd,env=scratch(d)
        for side in ("before","after"):
            exe=getattr(a,side).resolve(strict=True)
            raw[side],classes[side]=matrix(exe,cwd,env)
            need(sha(exe)==pins[side],"binary changed")
            need(not any(f.is_file() or f.is_symlink() for f in d.rglob("*")),"unexpected user-visible files")
    need(raw["before"].keys()==raw["after"].keys() and classes["before"]==classes["after"],"different case matrix")
    for label,before in raw["before"].items():
        need(raw["after"][label]==before,"byte mismatch on "+label+"; before="+digest(before)+" after="+digest(raw["after"][label]))
    side_classes=classes["before"]
    result=dict(binary_sha256=pins,version=VERSION.decode(),byte_identical_frames=len(raw["before"]),
                compare="Exact complete stdout response bytes, including key order and JSON-RPC envelope; fixed deterministic transport IDs, same synthetic cwd/env; no normalization",
                worker_processes_per_version=2,version_processes_per_version=1,host_callbacks=0,
                cases={k:dict(kind=side_classes[k],bytes=len(v),sha256=digest(v)) for k,v in raw["before"].items()},
                counts_by_kind={k:list(side_classes.values()).count(k) for k in sorted(set(side_classes.values()))},
                scope="standalone tool/plan_tool v7 over component v3; no live model, user files, injected crash, timings or new behavior")
    with a.output.open("x") as output:
        json.dump(result,output,indent=2,sort_keys=True); output.write("\n")

if __name__=="__main__": main()
