"""Legacy HTTP baseline and exact SessionStore projection over staged archives.

Use --mode baseline first to capture stock ordinary /conversation and /history
without sending any turns, then --mode compat. The latter opens the same old
schema through the read-only compatibility worker and ordinary SessionStore
code, NOT an HTTP daemon and NOT the rendered /history view.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from unified_source_oracle import CORE, STORAGE, encode,expected_select,file_sha,read_rows,require,stage_old_fixture

REFERENCE="bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f"
MODEL="859917bc6afdbb25fd3eea3d57f31cb53d42a0ced0f89b6e8c7cbc48b68f25d7"
RUNTIME="1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
MODEL_REL="crates/proteus-core/tests/fixtures/process_model.py"
RUNTIME_REL="examples/modules/component_runtime.py"


def save(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write("\n")


def sha_json(x):
    return hashlib.sha256(encode(x,sort_keys=True)).hexdigest()


def settings(b,args):
    component_id="storage" if args is None else "archive-readonly"
    backend=b if args is None else "archive-readonly"
    model_caps={f"supports_{k}":bool(k in ("streaming","system_role","developer_role")) for k in
        ["parallel_tool_calls","freeform_tools","json_schema","cache_hints","reasoning_config","file_input","tools","streaming","system_role","developer_role","image_input"]}
    model_caps.update(provider_hosted_tools=[],max_input_tokens=16000,max_output_tokens=2048)
    storage={"command":"/kit/storage","exports":{"session_storage":{backend:{}}},"transport":{"max_frame_bytes":134217728}}
    if args is not None:
        storage.update(command="/usr/bin/python3", args=["-B","/kit/compat.py",*args])
    return {"active_provider":"fixed-fixture","providers":{"fixed-fixture":{"provider":"fixed-fixture","model":"fixture","stream":True}},
            "modules":{"workflow":"coding.single_loop","context":"simple","policy":"allow_all","session_storage":backend},
            "agent_control":{"surface":"none"},"tools":{"enabled":[]},"components":{
                component_id:storage,
                "reference":{"command":"/kit/reference","exports":{"workflow":{"coding.single_loop":{}},"context":{"simple":{}},"policy":{"allow_all":{}}}},
                "fixture":{"command":"/usr/bin/python3","args":["-B","/kit/cold_http.py","model"],"exports":{"model":{"fixed-fixture":{}}}},
            },"module_config":{"model":{"fixed-fixture":{"descriptor":{"adapter_id":"fixture","capabilities":model_caps,"hosted_tools":[]}}}}}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("source-runs","run","cli","stock-worker","reference","core-source"):
        ap.add_argument("--"+name,type=Path,required=True)
    ap.add_argument("--mode",choices=("baseline","compat"),required=True)
    for name in ("baseline","compat-worker","extractor","carriers","compat-probe","receipt-manifest"):
        ap.add_argument("--"+name,type=Path)
    ap.add_argument("--db-name",default="archive.sqlite")
    ap.add_argument("--receipt-name",default="receipt.json")
    a=ap.parse_args()
    for p in (a.source_runs,a.run,a.cli,a.stock_worker,a.reference,a.core_source,a.baseline,a.compat_worker,a.extractor,a.carriers,a.compat_probe,a.receipt_manifest):
        if p is not None: require(p.is_absolute() and p.resolve()==p,"absolute canonical paths required")
    require(not a.run.exists() and not a.run.is_relative_to(a.source_runs) and not a.source_runs.is_relative_to(a.run),"fresh isolated output required")
    for file,pin in ((a.cli,CORE),(a.stock_worker,STORAGE),(a.reference,REFERENCE),(a.core_source/MODEL_REL,MODEL),(a.core_source/RUNTIME_REL,RUNTIME)):
        require(file_sha(file)==pin,"bad fixture pin: "+file.name)
    if a.mode=="compat":
        require(all((a.baseline,a.compat_worker,a.extractor,a.carriers,a.compat_probe,a.receipt_manifest)),"missing compatibility arguments")
        receipts={line["case"]:line for line in json.loads(a.receipt_manifest.read_bytes())}
        probe_hashes={k:file_sha(f) for k,f in (("native_core_probe",a.compat_probe),("archive_adapter",a.compat_worker),("native_extractor",a.extractor))}
    else:
        receipts={}
    a.run.mkdir(mode=0o700)
    results=[]
    for b in ("jsonl","sqlite"):
        for which in ("cut","control"):
            case_id=f"{b}-{which}"
            src=a.source_runs/(case_id+"-final")
            work=a.run/case_id
            work.mkdir(mode=0o700)
            stock=a.mode=="baseline"
            copied,receipt,protected,unchanged=stage_old_fixture(src,work/("sessions" if stock else "oracle-only"),b,which)
            rows=read_rows(copied,b)
            _,g_hash,_,_,_,_,messages=expected_select(rows,b,which,receipt["cold"])
            session=Path("/probe")/"sessions"/copied.parent.name/copied.name
            workspace=str(src/"project")
            for name in ("evidence","project","home","tmp","cache","config","data","state"):
                (work/name).mkdir(mode=0o700)
            visible=work
            blocked={str(src/"sessions"),str(src/"project"/"smoke.txt")}
            # The original workspace gets only an empty stand-in, never files.
            # In compat keep the independent old source copy outside `visible`.
            args=None
            compat_mounts=[]
            if not stock:
                visible=work/"isolated-http"
                visible.mkdir(mode=0o700)
                for name in ("evidence","project","home","tmp","cache","config","data","state"):
                    (visible/name).mkdir(mode=0o700)
                (visible/session.relative_to("/probe")).mkdir(mode=0o700,parents=True)
                blocked.update({"/probe/oracle-only","/kit/storage",str(a.stock_worker),str(copied)})
                carrier=a.carriers/case_id
                source_db,source_receipt=(carrier/a.db_name,carrier/a.receipt_name)
                cdb=visible/"carrier"
                cdb.mkdir(mode=0o700)
                db, ext=cdb/"archive.sqlite",cdb/"receipt.json"
                shutil.copyfile(source_db,db)
                shutil.copyfile(source_receipt,ext)
                pins={"db":file_sha(source_db),"receipt":file_sha(source_receipt)}
                require(file_sha(db)==pins["db"] and file_sha(ext)==pins["receipt"],"carrier copy differs")
                require(pins["receipt"]==receipts[case_id]["receipt_sha256"] and
                        receipts[case_id]["ordered_source_hash"]==receipt["cold"]["typed_records_sha256"],
                        "archive receipt differs from independently selected source/receipt anchor")
                args=["/kit/extractor","/kit/carrier/archive.sqlite","/kit/carrier/receipt.json",pins["receipt"],
                      "/probe",workspace,str(session)]
                compat_mounts=["--ro-bind",str(a.compat_worker),"/kit/compat.py",
                               "--ro-bind",str(a.extractor),"/kit/extractor",
                               "--ro-bind",str(a.compat_probe),"/kit/probe",
                               "--ro-bind",str(cdb),"/kit/carrier"]
            else:
                compat_mounts=["--ro-bind",str(a.stock_worker),"/kit/storage"]
            save(visible/"settings.json",settings(b,args))
            save(visible/"run-spec.json",dict(session=str(session),blocked=sorted(blocked)))
            mount_src=[]
            if stock:
                for origin,(cp,_) in protected.items():
                    if cp.name not in ("journal.sqlite-wal","journal.sqlite-journal"):
                        mount_src.extend(("--ro-bind",str(cp),str(Path("/probe")/cp.relative_to(visible))))
            stock_mounts=[] if not stock else ["--ro-bind",str(a.cli),"/kit/cli","--ro-bind",str(a.reference),"/kit/reference",
                 "--ro-bind",str(a.core_source/MODEL_REL),"/kit/source/"+MODEL_REL,
                 "--ro-bind",str(a.core_source/RUNTIME_REL),"/kit/source/"+RUNTIME_REL,
                 "--ro-bind",str(Path(__file__).resolve().with_name("cold_http.py")),"/kit/cold_http.py"]
            cmd=["bwrap","--die-with-parent","--new-session","--unshare-pid","--ro-bind","/usr","/usr",
                 "--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                 "--dev","/dev","--proc","/proc","--tmpfs","/tmp","--dir",workspace,
                 "--bind",str(visible),"/probe",*mount_src,*stock_mounts,
                 *compat_mounts,"--chdir","/probe","--clearenv","--"]
            if stock:
                cmd.extend(("/usr/bin/python3","-B","/kit/cold_http.py","http"))
            else:
                # The real writable core daemon intentionally does not admit a
                # read-only archive as its default session. Use unchanged
                # SessionStore APIs without launching a daemon or any model.
                cmd.extend(("/bin/sh","-ec",
                    'for p in "$1" "$2" "$3" "$4"; do test ! -e "$p"; done; shift 4; exec /kit/probe /probe/settings.json /probe/project "$1"',
                    "ordinary-store",str(src/"sessions"),str(src/"project"/"smoke.txt"),"/kit/storage","/probe/oracle-only",str(session)))
            r=subprocess.run(cmd,stdin=subprocess.DEVNULL,text=True,capture_output=True,timeout=35)
            evidence=visible/"evidence"
            log=(evidence/"server.log").read_text() if (evidence/"server.log").exists() else ""
            require(r.returncode==0,r.stderr[:2800]+log[-2800:])
            witness=json.loads(r.stdout)
            def load(at,name):
                return json.loads((at/(name+".json")).read_bytes())
            id_expected=receipt["cold"]["session_id"]
            rev=receipt["cold"]["revision"]["history_revision"]
            if stock:
                convo=load(evidence,"conversation")
                history=load(evidence,"history")
                require(convo["source"]["session_id"]==id_expected and convo["source"]["revision"]==convo["conversation"]["revision"]==rev,
                        "ordinary conversation wrong identity/revision")
                require(convo["conversation"]["messages"]==messages,"ordinary conversation differs from independent persisted canonical history")
                res={"backend":b,"scenario":which,"mode":a.mode,"conversation_revision":rev,
                     "conversation_messages":len(messages),"display_rows":len(history),"canonical_history_sha256":g_hash,
                     "conversation_response_sha256":sha_json(convo),"history_response_sha256":sha_json(history),**witness}
            else:
                old=a.baseline/case_id/"evidence"
                convo=load(old,"conversation")
                require(witness["session_id"]==convo["source"]["session_id"]==id_expected and
                        witness["history_revision"]==convo["conversation"]["revision"]==rev and
                        witness["source_last_seq"]==len(rows) and witness["messages"]==convo["conversation"]["messages"]==messages and
                        witness["ordered_history_sha256"]==g_hash and
                        witness["typed_records_sha256"]==receipt["cold"]["typed_records_sha256"],
                        "SessionStore projection vs independent old source / stock HTTP canonical conversation mismatch")
                require(witness["unsettled_turns"]==int(which=="cut") and witness["unresolved_tool_calls"]==0,"wrong native execution projection counters")
                require(file_sha(db)==pins["db"] and file_sha(ext)==pins["receipt"],"ordinary read changed archive or receipt")
                require(not list((visible/session.relative_to("/probe")).iterdir()),"test input locator was materialized or written")
                save(evidence/"session-store-projection.json",witness)
                res={"backend":b,"scenario":which,"mode":a.mode,"conversation_revision":rev,
                     "conversation_messages":len(messages),"source_sequence":len(rows),"canonical_history_sha256":g_hash,
                     "stock_ordinary_http_conversation_canonical_fields_equal":True,"donor_and_stock_worker_hidden":True,
                     "ordinary_session_store_projection":True,"candidate_http":False,"candidate_display":False,"complete_session":False,
                     "typed_records_sha256":witness["typed_records_sha256"],"unsettled_turns":witness["unsettled_turns"],
                     "unresolved_tool_calls":witness["unresolved_tool_calls"],"binary_or_adapter_sha256":probe_hashes}
            unchanged()
            res["preserved_old_source_and_oracle_copy"]=True
            results.append(res)
            print(json.dumps(res),flush=True)
    save(a.run/"results.json",results)

if __name__=="__main__":
    main()
