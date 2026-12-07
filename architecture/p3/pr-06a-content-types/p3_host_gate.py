#!/usr/bin/env python3
"""Actual conformance CLI / ComponentBroker acceptance for one external synthetic tool/v7 worker."""
import argparse, hashlib, json, os, re, selectors, shutil, signal, subprocess, sys, tempfile
from pathlib import Path

CID="external-author-evidence"
MODULE="external-author-probe"
TOOL="external_author_probe"
CASES=("ok","domain_error","module_error","wrong_call_id","disconnect")
MAX_LINE=256*1024
MAX_FRAMES=12
IMAGE="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
CALL="external-author-case-call"
EXECUTION="716d1bc9-dd92-4af6-8a57-fe9df500a9a6"
EXPORT={"slot":"tool","module_id":MODULE}
SCHEMA=dict(type="object",required=["case"],properties=dict(case=dict(type="string",enum=list(CASES))),
            additionalProperties=False)
TOOL_OK=dict(call_id=CALL,ok=True,output="",error=None,metadata={"fixture":{"kind":"external-author"}},
             content=[dict(type="text",text="строка\nβ"),dict(type="json",value={"rows":[1,None,True]}),
                      dict(type="image",mime_type="image/png",data=IMAGE),
                      dict(type="binary",mime_type="application/octet-stream",data="AAF//w==")])
TOOL_REFUSAL=dict(call_id=CALL,ok=False,output="",content=[],error="synthetic domain refusal",metadata=None)

def need(value,msg):
    if not value: raise RuntimeError(msg)
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def canonical(p):
    return json.dumps(p,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
def consistent_sha(o):
    return hashlib.sha256(canonical(o)).hexdigest()
def mk(path):
    path.mkdir(mode=0o700);return path
def isolated_env(home):
    return dict(LC_ALL="C",LANG="C",TZ="UTC",**{k:str(home) for k in
            ("HOME","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","TMPDIR","XDG_RUNTIME_DIR")})
def bridge(worker,trace):
    # Never furnish or re-encode wire frames. Only the synthetic witness file
    # sees a copy. No host callbacks, command helpers, network or credentials.
    with trace.open("xb",buffering=0) as log:
        def note(obj): log.write(canonical(obj)+b"\n")
        p=subprocess.Popen([str(worker)],env=isolated_env(Path.cwd()),stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        note(dict(started=True))
        n=0
        with selectors.DefaultSelector() as sel:
            sources={"request":sys.stdin.buffer,"response":p.stdout}
            dest={"request":p.stdin,"response":sys.stdout.buffer}
            pending={d:bytearray() for d in sources}
            for d,s in sources.items(): sel.register(s,selectors.EVENT_READ,d)
            try:
                while True:
                    active=sel.select(timeout=6)
                    need(active,"proxy idle bound for synthetic fixture exceeded")
                    for key,_ in active:
                        d=key.data; chunk=os.read(key.fd,65536)
                        if not chunk:
                            need(not pending[d],"partial NDJSON frame")
                            sel.unregister(key.fileobj)
                            if d=="request":
                                p.stdin.close()
                            else:
                                # Emit observed worker exit code before closing proxy stdout.
                                rc=p.wait(timeout=2);note(dict(exit_status=rc));return rc
                        else:
                            acc=pending[d];acc.extend(chunk)
                            while b"\n" in acc:
                                raw,_,rest=acc.partition(b"\n"); acc[:]=rest
                                n+=1
                                need(n<=MAX_FRAMES and 0<len(raw)<MAX_LINE,"unbounded synthetic messages")
                                note(dict(direction=d,frame=json.loads(raw)))
                                target=dest[d]
                                data=raw+b"\n"
                                for offset in range(0,len(data),4096):
                                    target.write(data[offset:offset+4096])
                                target.flush()
                            need(len(acc)<MAX_LINE,"unbounded partial synthetic message")
            finally:
                if p.poll() is None:
                    p.kill();p.wait(timeout=2)
def request_home(parent):
    p=mk(parent/"fixture-home");return p
def params(case,home):
    if case in ("list","bad_version"): return None
    return dict(call=dict(id=CALL,name=TOOL,args={"case":case},surface="function",raw_arguments=None),
      cwd=str(home),attribution=dict(execution_id=EXECUTION,agent=None),skills=dict(disabled=[],packages=[]))
def run(host,worker,case,work):
    home=request_home(work)
    trace=work/"wire.jsonl"; shim=work/"shim"
    if worker:
        shim.write_text("#!"+sys.executable+"\nimport os,sys\n"+
            "os.execv(sys.executable,[sys.executable,'-B',"+repr(str(Path(__file__).resolve()))+
            ",'--bridge',"+repr(str(worker))+","+repr(str(trace))+"])\n")
    else:
        # Only v8 calibration uses an executable sentinel. No positive evidence
        # may come from it. If invocation is not rejected, startup becomes visible.
        shim.write_text("#!"+sys.executable+"\nfrom pathlib import Path\n"+
                       "Path("+repr(str(trace))+").write_text('launched')\nraise SystemExit(93)\n")
    shim.chmod(0o700)
    version="v8" if case=="bad_version" else "v7"
    method="list" if case in ("list","bad_version") else "invoke"
    payload=params(case,home)
    cmd=[str(host),"--component-id",CID,"--export",canonical(dict(EXPORT,contract_version=version,module_config={})).decode(),
         "--cwd",str(home),"--timeout-ms","3000","--probe-export","tool/"+MODULE,"--probe-method",method,
         "--probe-params",canonical(payload).decode(),"--",str(shim)]
    p=subprocess.Popen(cmd,cwd=home,env=isolated_env(home),stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try: out,err=p.communicate(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=4);raise
    need(not list(home.iterdir()),"worker or host wrote outside the witness file")
    e=err.decode()
    if case=="bad_version":
        need(p.returncode==1 and not out and 'process contract is not admitted: slot "tool", contract "v8"' in e and
             not trace.exists(),"v8 not refused before worker launch: "+repr(e))
        return dict(host_refused_unsupported_tool_version_before_spawn=True,no_provider_dispatch=True)
    need(trace.is_file(), "worker not observed: "+repr(e))
    events=[json.loads(line) for line in trace.read_text().splitlines()]
    need(events[0]=={"started":True},"missing actual child launch")
    rq=[v["frame"] for v in events if v.get("direction")=="request"]
    rs=[v["frame"] for v in events if v.get("direction")=="response"]
    need(all(x.get("jsonrpc")=="2.0" for x in rq+rs) and all("method" not in r for r in rs),
         "callbacks/notifications or non-RPC response")
    need([x["method"] for x in rq]==["initialize",method] and len({r["id"] for r in rq})==2,
         "worker received duplicate, hidden callback or alternate dispatch")
    init=rq[0]["params"]; ex,=init["exports"]
    need(init["protocol_version"]=="v3" and init["component_id"]==CID and all(ex[k]==v for k,v in
         dict(EXPORT,composition="ordered_many",contract_version="v7",module_config={}).items()),"wrong normalized initialize config")
    need(len(rs)>=1 and rs[0]["id"]==rq[0]["id"] and rs[0]["result"]["protocol_version"]=="v3",
         "wrong/absent actual worker manifest")
    man_export,=rs[0]["result"]["exports"]
    need(all(man_export[k]==v for k,v in dict(EXPORT,composition="ordered_many",contract_version="v7").items()),
         "worker manifest disagrees with host binding")
    invoke=rq[1]["params"]
    need(invoke["export"]==EXPORT and invoke["params"]==payload and invoke["lineage"]==
         {"root_invocation_id":rq[1]["id"],"parent_invocation_id":None,"depth":0},
         "host changed request or non-root lineage")
    if case=="disconnect":
        need(p.returncode==1 and not out and "conformance probe lost its component" in e and len(rs)==1 and
             events[-1]=={"exit_status":86}, "not genuine worker EOF mapped to broker ComponentLost: "+repr(e))
        return dict(host_terminal="component_lost",worker_exit=86,zero_reply_after_invoke=True)
    need(len(rs)==2 and rs[1]["id"]==rq[1]["id"],"foreign or missing tool reply")
    if case in ("module_error","wrong_call_id"):
        expected="synthetic module invocation failed" if case=="module_error" else "tool result call_id does not match the invocation"
        r=rs[1]
        need(p.returncode==1 and not out and "conformance probe returned a module error" in e and
             expected in e and r["error"]["code"]==-32000 and expected in json.dumps(r["error"],ensure_ascii=False) and
             "result" not in r,"module RPC error not isolated: "+repr(e))
        return dict(host_terminal="module_error",wire_code=-32000,typed_tool_result=False)
    need(p.returncode==0 and out and not e,"host did not report successful RPC terminal: "+repr(e))
    report=json.loads(out)
    probe=report["probe"]; expo,=report["exports"]
    need(report["handshake"]=="success" and report["component_id"]==CID and report["protocol_version"]=="v3" and
         all(expo[k]==v for k,v in dict(EXPORT,contract_version="v7",composition="ordered_many").items()) and
         probe["terminal"]=="success" and probe["method"]==method and probe["export"]==EXPORT and
         probe["notifications"]==[] and probe["result"]==rs[1]["result"],"host report diverged from original typed worker response")
    typed=probe["result"]["result"]
    if case=="list":
        entry,=typed; spec=entry["spec"]
        need(spec["name"]==TOOL and spec["safety"]=="ReadOnly" and spec["input_schema"]==SCHEMA and
            entry["model_visible"] is True and entry["user_command"] is None,"catalog identity/safety/schema differs")
        return dict(host_terminal="success",export_count=1,read_only=True,catalog_sha256=consistent_sha(typed))
    want=TOOL_OK if case=="ok" else TOOL_REFUSAL
    need(typed==want,"native typed output mismatch: "+repr(typed))
    return dict(host_terminal="success",domain_ok=typed["ok"],tool_content_kinds=[v["type"] for v in typed["content"]],
                typed_result_sha256=consistent_sha(typed))

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--host",type=Path,required=True);a.add_argument("--host-sha",required=True)
    a.add_argument("--worker",type=Path);a.add_argument("--worker-sha")
    a.add_argument("--host-tree");a.add_argument("--worker-tree")
    a.add_argument("--scratch",type=Path,default=Path("/tmp"))
    a.add_argument("--v8-only",action="store_true",help="prelaunch negative only, no worker/positive evidence")
    a=a.parse_args()
    host=a.host.resolve(strict=True);worker=a.worker.resolve(strict=True) if a.worker else None
    if a.v8_only:
        need(not (worker or a.worker_sha or a.worker_tree or a.host_tree),"v8-only receipt deliberately avoids tree attribution")
    else:
        need(worker is not None and re.fullmatch("[a-f0-9]{40}",a.host_tree or "") and
             re.fullmatch("[a-f0-9]{40}",a.worker_tree or ""),"exact host and author worker source and binary pins required")
    def sealed():
        expected=[(host,a.host_sha)]
        if worker: expected.append((worker,a.worker_sha))
        need(all(re.fullmatch("[a-f0-9]{64}",sig or "") and sha(p)==sig for p,sig in expected),"binary receipt mismatch")
    sealed()
    need(shutil.disk_usage(a.scratch).free>=536*1024**2 and shutil.disk_usage("/workspace").free>=2*1024**3,
         "insufficient safe scratch floor, no build or cleanup performed")
    with tempfile.TemporaryDirectory(prefix="p3-tool-v7-host-",dir=a.scratch) as td:
        p=Path(td)
        checks=("bad_version",) if a.v8_only else ("bad_version","list")+CASES
        r={case:run(host,worker,case,mk(p/case)) for case in checks}
    sealed()
    print(json.dumps(dict(binary_sha256=dict(host=a.host_sha,worker=a.worker_sha),source_trees=dict(host=a.host_tree,worker=a.worker_tree),
                          actual_public_conformance_cli=True,v8_only=a.v8_only,cases=r),ensure_ascii=False,sort_keys=True,indent=2))

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--bridge":
        sys.exit(bridge(Path(sys.argv[2]),Path(sys.argv[3])))
    main()
