#!/usr/bin/env python3
"""Supplement to the 06d Plan native A/B. No terminal or shell is started."""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path
from shutil import disk_usage

PINS = ("1f84e7da933bf7608e349722f38ca9c8b8672ac2a51b64a70ebc543d9fb22b70",
        "360b7c07b364c19793e00324e34f311e01ae24369a3dee508817de90444f3039")
DRIVER = "543c7c587ef71db508b7760bd1f1b909d95d59fcafeb4d6b3eedc901ed0cf0cf"

def check(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def run(driver, binary, cwd, env):
    with driver.Protocol(binary, cwd, env) as proc:
        driver.init(proc, {}, ["tool_terminal/v1"])
        context={"cwd": str(cwd), "attribution":{"execution_id":driver.EXEC, "agent":None},
                 "skills":{"disabled":[],"packages":[]}}
        # Valid Read request with the older/defaulted form of invocation context
        # (no config). Plan declares no terminal; this must never open one.
        req={"request":{"handle":"synthetic-never-issued",
                        "action":{"type":"read","cursor":None,"max_bytes":1,"wait_ms":0}},
             "context":context}
        driver.envelope(proc,"unavailable-terminal-read","terminal_control",req,
                        "tool export has no terminal provider")
        # ToolCall::raw_arguments is optional; repeated marker fields are not
        # required to be serialized explicitly when unused by normal callers.
        data=driver.invoke_input(cwd,"optional-absent", {"explanation":None,"plan":[]})
        del data["call"]["raw_arguments"]
        data["call"]["id"]="совместимость-🙂"
        result=driver.unpack(proc,"invoke-with-optional-omission","invoke",data)
        check(result=={"call_id":"совместимость-🙂","ok":True,"output":"Plan updated",
                       "content":[],"error":None,"metadata":{"plan":[],"explanation":None,
                       "pending":0,"in_progress":0,"completed":0}}, "tool output mismatch")
        proc.finish()
        return {k:v for k,v in proc.raw.items() if k!="initialize"}

def main():
    p=argparse.ArgumentParser()
    for n in ("driver","before","after","scratch","out"): p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    check(sha(a.driver)==DRIVER,"wire driver digest changed")
    spec=importlib.util.spec_from_file_location("plan_wire",a.driver)
    d=importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
    check(disk_usage("/tmp").free>=562036736 and disk_usage(a.scratch).free>=2147483648,"disk floors")
    paths=[v.resolve(strict=True) for v in (a.before,a.after)]
    for path,pin in zip(paths,PINS):
        check(sha(path)==pin and os.access(path,os.X_OK),"unsealed Plan binary")
    with tempfile.TemporaryDirectory(dir=a.scratch) as tmp:
        cwd,env=d.scratch(Path(tmp))
        before, after=(run(d,path,cwd,env) for path in paths)
        check(before==after,"synthetic PRE/POST wire mismatch")
        check(not any(f.is_file() or f.is_symlink() for f in Path(tmp).rglob("*")),"unexpected output files")
    check(all(sha(path)==pin for path,pin in zip(paths,PINS)),"artifact changed")
    receipt={"scope":"two additional standalone v3/tool-v7 wire cases, not aggregate reference or normal Core route",
             "driver_sha256":DRIVER,"source_sha256":sha(Path(__file__)),"binary_sha256":{"before":PINS[0],"after":PINS[1]},
             "compared_new_frames":len(before),"host_callbacks":0,"filesystem_outputs":0,
             "responses":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest(),"rpc":json.loads(v)} for k,v in before.items()}}
    with a.out.open("x") as f: json.dump(receipt,f,indent=2,ensure_ascii=False); f.write("\n")
if __name__=="__main__":
    sys.dont_write_bytecode=True
    main()
